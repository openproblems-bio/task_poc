"""Register your own dataset in the LaminDB instance, so that scripts/fetch_dataset.py can fetch it.

The dataset must be an AnnData zarr store with the slots of a common dataset (see
REQUIRED_SLOTS below). This script checks the slots, then stores the dataset as an
artifact and prints its uid. Run it from the root of the repository, which needs write
access to the instance in `.lamin/current_instance`:

    uv run scripts/upload_dataset.py \\
      --input my_dataset.anndata.zarr \\
      --key resources_test/datasets/my_source/my_dataset/dataset.anndata.zarr \\
      --description "My dataset, subsampled to 1000 cells"

Then run the benchmark on it:

    # put the uid in scripts/fetch_dataset.py, then
    uv run scripts/fetch_dataset.py
    uv run python/run_benchmark.py
"""

import argparse

import anndata as ad
import lamindb as ln

# the slots that process_dataset reads, from src/api/file_common_dataset.yaml in the template
REQUIRED_SLOTS = {
  "layers": ["counts", "normalized"],
  "obs": ["cell_type", "batch"],
  "var": ["hvg", "hvg_score"],
  "obsm": ["X_pca"],
  "uns": ["dataset_id", "dataset_name", "dataset_summary", "dataset_description", "normalization_id"],
}

parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
parser.add_argument("--input", required=True, help="AnnData zarr store, e.g. my_dataset.anndata.zarr")
parser.add_argument("--key", required=True, help="Where to store it in the instance")
parser.add_argument("--description", required=True, help="One line about the dataset")
args = parser.parse_args()

# check the slots before uploading anything
adata = ad.read_zarr(args.input)
missing = []
for slot, names in REQUIRED_SLOTS.items():
  present = getattr(adata, slot).keys()
  missing += [f"{slot}/{name}" for name in names if name not in present]
if missing:
  raise ValueError(f"{args.input} is missing required slots: {', '.join(missing)}")

# record this script and its run as the origin of the artifact
ln.track()

artifact = ln.Artifact(args.input, key=args.key, description=args.description).save()
print(f"Stored as artifact {artifact.uid}")

ln.finish()
