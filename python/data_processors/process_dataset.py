"""Split a common dataset into train, test and solution files.

The cells of one batch are held out as test cells. The test file has no labels: those are
only in the solution file, which methods never see.
"""

import argparse

import anndata as ad

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input", default="resources_test/common/cxg_mouse_pancreas_atlas/dataset.anndata.zarr")
parser.add_argument("--output_train", default="output/python/train.anndata.zarr")
parser.add_argument("--output_test", default="output/python/test.anndata.zarr")
parser.add_argument("--output_solution", default="output/python/solution.anndata.zarr")
args = parser.parse_args()

print("Reading input file", flush=True)
adata = ad.read_zarr(args.input)

# hold out the first batch in sorted order, so that R picks the same one
test_batch = sorted(adata.obs["batch"].unique())[0]
print(f"Holding out batch '{test_batch}' as test cells", flush=True)
is_test = (adata.obs["batch"] == test_batch).to_numpy()
train = adata[~is_test]
test = adata[is_test]

# train: what a method learns from, labels included
output_train = ad.AnnData(
  layers={"counts": train.layers["counts"], "normalized": train.layers["normalized"]},
  obs=train.obs[["cell_type", "batch"]].rename(columns={"cell_type": "label"}),
  var=train.var[["hvg", "hvg_score"]],
  obsm={"X_pca": train.obsm["X_pca"]},
  uns={"dataset_id": adata.uns["dataset_id"], "normalization_id": adata.uns["normalization_id"]},
)

# test: what a method predicts for, without labels
output_test = ad.AnnData(
  layers={"counts": test.layers["counts"], "normalized": test.layers["normalized"]},
  obs=test.obs[["batch"]],
  var=test.var[["hvg", "hvg_score"]],
  obsm={"X_pca": test.obsm["X_pca"]},
  uns={"dataset_id": adata.uns["dataset_id"], "normalization_id": adata.uns["normalization_id"]},
)

# solution: the test cells with their labels, plus the dataset metadata, for the metrics
uns_solution = [
  "dataset_id", "dataset_name", "dataset_url", "dataset_reference", "dataset_summary",
  "dataset_description", "dataset_organism", "normalization_id",
]
output_solution = ad.AnnData(
  layers={"counts": test.layers["counts"], "normalized": test.layers["normalized"]},
  obs=test.obs[["cell_type", "batch"]].rename(columns={"cell_type": "label"}),
  var=test.var[["hvg", "hvg_score"]],
  obsm={"X_pca": test.obsm["X_pca"]},
  # dataset_url, dataset_reference and dataset_organism are optional
  uns={key: adata.uns[key] for key in uns_solution if key in adata.uns},
)

print("Writing output files", flush=True)
output_train.write_zarr(args.output_train)
output_test.write_zarr(args.output_test)
output_solution.write_zarr(args.output_solution)
