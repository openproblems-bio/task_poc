"""Positive control: predict the true labels, taken from the solution.

A method should never beat this. If it scores below the maximum of a metric, the metric
or the pipeline is off.
"""

import argparse

import anndata as ad

METHOD_ID = "true_labels"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input_train", default="output/python/train.anndata.zarr")
parser.add_argument("--input_test", default="output/python/test.anndata.zarr")
parser.add_argument("--input_solution", default="output/python/solution.anndata.zarr")
parser.add_argument("--output", default=f"output/python/{METHOD_ID}/prediction.anndata.zarr")
args = parser.parse_args()

print("Reading input files", flush=True)
input_train = ad.read_zarr(args.input_train)
input_test = ad.read_zarr(args.input_test)
input_solution = ad.read_zarr(args.input_solution)

print("Generating predictions", flush=True)
label_pred = input_solution.obs["label"].to_numpy()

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
