# task_poc

A proof of concept of an [OpenProblems](https://openproblems.bio) benchmark, written as plain scripts. It implements the same benchmark as [`task_template`](https://github.com/openproblems-bio/task_template): predict the cell type labels of held-out cells (label projection) on the mouse pancreatic islet atlas test dataset.

Build your benchmark like this first. Once the scripts work and the scores make sense, port them to the `task_template` structure (Viash components, Docker, Nextflow, CI), see [Porting to `task_template`](#porting-to-task_template). Every script here maps to one component there, and every file it writes has the format the template expects, so the port is mostly moving files and adding configs.

```
scripts/fetch_dataset.py       LaminDB -> resources_test/.../dataset.anndata.zarr
python/
  data_processors/process_dataset.py   dataset -> train, test, solution
  methods/logistic_regression.py       train, test -> prediction
  control_methods/true_labels.py       train, test, solution -> prediction
  control_methods/random_labels.py     train, test, solution -> prediction
  metrics/accuracy.py                  solution, prediction -> score
  run_benchmark.py                     runs all of the above, writes scores.csv
scripts/upload_dataset.py      your dataset -> LaminDB
```

An R version of the same scripts will live in `r/`.

## Setup

1. Create an account at [lamin.ai](https://lamin.ai) and copy your API key from [lamin.ai/settings](https://lamin.ai/settings).
2. Install [uv](https://docs.astral.sh/uv/getting-started/installation/).
3. Clone this repository and log in:

```bash
git clone https://github.com/openproblems-bio/task_poc.git
cd task_poc
uv run lamin login
```

You don't need to connect to the instance yourself: `.lamin/current_instance` tells lamindb to use `openproblems-bio/openproblems-staging` whenever you run something from the root of this repository. It's what `lamin connect openproblems-bio/openproblems-staging` would write.

uv installs the Python dependencies, pinned in `pyproject.toml` and `uv.lock`, the first time you `uv run` something.

## How to run

From the root of the repository:

```bash
# download the dataset from LaminDB
uv run scripts/fetch_dataset.py

# run the benchmark
uv run python/run_benchmark.py
```

This writes all outputs to `output/python/` and ends with:

```
                        dataset_id normalization_id           method_id metric_id  metric_value
cxg_mouse_pancreas_atlas_subsample        log_cp10k         true_labels  accuracy      1.000000
cxg_mouse_pancreas_atlas_subsample        log_cp10k       random_labels  accuracy      0.722892
cxg_mouse_pancreas_atlas_subsample        log_cp10k logistic_regression  accuracy      0.963855

The controls bracket the method.
```

`run_benchmark.py` exits with an error unless `true_labels` scores 1 and `random_labels < logistic_regression <= true_labels`. Note how high `random_labels` scores: 508 of the 600 cells are beta cells, so guessing "type B pancreatic cell" is right most of the time. This is exactly why a benchmark needs controls.

Every step is a standalone script with file paths as arguments, so you can also run a single step, for example:

```bash
uv run python/methods/logistic_regression.py --inverse_regularization_strength 0.1
uv run python/metrics/accuracy.py
cat output/python/logistic_regression/accuracy.score.json
```

## Walkthrough

### Fetching the dataset

[`scripts/fetch_dataset.py`](scripts/fetch_dataset.py) gets the dataset by its uid, downloads it to the lamindb cache and copies it to where `process_dataset.py` expects it:

```python
artifact = ln.Artifact.get("NcNUHGCs1hm3sYJ70005")
path = artifact.cache(is_run_input=False)
shutil.copytree(path, "resources_test/common/cxg_mouse_pancreas_atlas/dataset.anndata.zarr", dirs_exist_ok=True)
```

This is the only script that talks to LaminDB. `is_run_input=False` means it only reads: nothing is recorded in the instance.

### Splitting the dataset

[`python/data_processors/process_dataset.py`](python/data_processors/process_dataset.py) holds out one batch as test cells. The first batch in sorted order, so the split is the same every time, in Python and in R:

```python
test_batch = sorted(adata.obs["batch"].unique())[0]
is_test = (adata.obs["batch"] == test_batch).to_numpy()
```

It then writes three files. The labels go in train and solution, but not in test: methods get train and test, and can't peek at labels they are never given.

```python
output_test = ad.AnnData(
  layers={"counts": test.layers["counts"], "normalized": test.layers["normalized"]},
  obs=test.obs[["batch"]],
  var=test.var[["hvg", "hvg_score"]],
  obsm={"X_pca": test.obsm["X_pca"]},
  uns={"dataset_id": adata.uns["dataset_id"], "normalization_id": adata.uns["normalization_id"]},
)
output_test.write_zarr(args.output_test)
```

| file | layers | obs | var | obsm | uns |
|---|---|---|---|---|---|
| `train.anndata.zarr` | `counts`, `normalized` | `label`, `batch` | `hvg`, `hvg_score` | `X_pca` | `dataset_id`, `normalization_id` |
| `test.anndata.zarr` | `counts`, `normalized` | `batch` | `hvg`, `hvg_score` | `X_pca` | `dataset_id`, `normalization_id` |
| `solution.anndata.zarr` | `counts`, `normalized` | `label`, `batch` | `hvg`, `hvg_score` | `X_pca` | `dataset_id`, `normalization_id`, `dataset_name`, ... |

### Methods and controls

[`python/methods/logistic_regression.py`](python/methods/logistic_regression.py) trains on the PCA embedding of the train cells and predicts the test cells:

```python
classifier = sklearn.linear_model.LogisticRegression(C=args.inverse_regularization_strength)
classifier.fit(input_train.obsm["X_pca"], input_train.obs["label"].astype(str))
label_pred = classifier.predict(input_test.obsm["X_pca"])
```

A prediction is an AnnData with one `obs` column, `label_pred`, for the same cells as the test file:

```python
output = ad.AnnData(
  obs={"label_pred": label_pred},
  uns={
    "dataset_id": input_train.uns["dataset_id"],
    "normalization_id": input_train.uns["normalization_id"],
    "method_id": METHOD_ID,
  },
)
output.obs_names = input_test.obs_names
output.write_zarr(args.output)
```

The control methods write the same output, but also get the solution. [`true_labels`](python/control_methods/true_labels.py) copies the true labels (a positive control: the best possible score). [`random_labels`](python/control_methods/random_labels.py) draws labels at random from the train label distribution (a negative control: what you get without learning anything).

### Computing a score

[`python/metrics/accuracy.py`](python/metrics/accuracy.py) compares a prediction with the solution and writes the score as JSON:

```python
accuracy = np.mean(label == label_pred)

output = {
  "dataset_id": input_prediction.uns["dataset_id"],
  "normalization_id": input_prediction.uns["normalization_id"],
  "method_id": input_prediction.uns["method_id"],
  "metric_ids": ["accuracy"],
  "metric_values": [float(accuracy)],
}
with open(args.output, "w") as f:
  json.dump(output, f, indent=2)
```

`metric_ids` and `metric_values` are lists, because one metric script can compute several related metrics at once.

### Running everything

[`python/run_benchmark.py`](python/run_benchmark.py) runs each script with `subprocess`, method by method, then reads every score file into one long table with columns `dataset_id`, `normalization_id`, `method_id`, `metric_id` and `metric_value`, and writes it to `output/python/scores.csv`.

## Using your own dataset

Your dataset needs the slots that `process_dataset.py` reads, those of a [common dataset](https://github.com/openproblems-bio/task_template/blob/main/src/api/file_common_dataset.yaml):

* `layers`: `counts`, `normalized`
* `obs`: `cell_type`, `batch`
* `var`: `hvg`, `hvg_score`
* `obsm`: `X_pca`
* `uns`: `dataset_id`, `dataset_name`, `dataset_summary`, `dataset_description`, `normalization_id`

Save it as an AnnData zarr store (`adata.write_zarr("my_dataset.anndata.zarr")`) and register it in the instance with [`scripts/upload_dataset.py`](scripts/upload_dataset.py), which checks the slots first. You need write access to the instance for this.

```bash
uv run scripts/upload_dataset.py \
  --input my_dataset.anndata.zarr \
  --key resources_test/datasets/my_source/my_dataset/dataset.anndata.zarr \
  --description "My dataset, subsampled to 1000 cells"
```

It prints the uid of the new artifact. Put that uid in `scripts/fetch_dataset.py`, and fetch and run as before.

Keep the dataset small while developing (a few thousand cells at most), so a run of the whole benchmark takes seconds.

## Porting to `task_template`

Each script becomes the `script.py` of a Viash component. Its arguments become the `arguments` of the component, and the formats of the files it reads and writes become the `src/api` files.

| this repository | `task_template` |
|---|---|
| `scripts/fetch_dataset.py` | `info.test_resources` in `_viash.yaml` |
| `python/data_processors/process_dataset.py` | `src/data_processors/process_dataset/script.py` |
| `python/methods/logistic_regression.py` | `src/methods/logistic_regression/script.py` |
| `python/control_methods/true_labels.py` | `src/control_methods/true_labels/script.py` |
| `python/control_methods/random_labels.py` | `src/control_methods/random_labels/script.py` |
| `python/metrics/accuracy.py` | `src/metrics/accuracy/script.py` |
| `python/run_benchmark.py` | `src/workflows/run_benchmark/main.nf` |
| the file formats in the walkthrough | `src/api/file_*.yaml` |
| `scripts/upload_dataset.py` | the `openproblems-bio/datasets` repository |

What the port adds:

* **A `config.vsh.yaml` per component**: its arguments, a Docker image with its dependencies, and metadata (label, description, references). In the script, the `argparse` block becomes a `## VIASH START` block.
* **`src/api` files**: `file_*.yaml` describe each file format, `comp_*.yaml` the inputs and outputs of each type of component.
* **Unit tests**: `viash test` runs each component on the test resources and checks its output against the `src/api` files.
* **The workflow**: a Nextflow workflow runs every method on every dataset, on a laptop or on a cluster, and can store the results in LaminDB.

## License

MIT, see [LICENSE](LICENSE).
