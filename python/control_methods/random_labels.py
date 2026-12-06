"""Negative control: predict random labels, drawn from the label distribution of the train cells.

Any method that learns something should beat this.
"""

import argparse

import anndata as ad
import numpy as np

METHOD_ID = "random_labels"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input_train", default="output/python/train.anndata.zarr")
parser.add_argument("--input_test", default="output/python/test.anndata.zarr")
parser.add_argument("--input_solution", default="output/python/solution.anndata.zarr")
parser.add_argument("--output", default=f"output/python/{METHOD_ID}/prediction.anndata.zarr")
parser.add_argument("--seed", type=int, default=1)
args = parser.parse_args()

print("Reading input files", flush=True)
input_train = ad.read_zarr(args.input_train)
input_test = ad.read_zarr(args.input_test)

print("Computing label distribution", flush=True)
label_counts = input_train.obs["label"].astype(str).value_counts()
label_freqs = label_counts / label_counts.sum()

print("Generating predictions", flush=True)
rng = np.random.default_rng(args.seed)
label_pred = rng.choice(label_freqs.index.to_numpy(), size=input_test.n_obs, p=label_freqs.to_numpy())

print("Writing output file", flush=True)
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
