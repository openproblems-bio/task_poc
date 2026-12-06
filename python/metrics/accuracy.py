"""Score a prediction: the fraction of test cells whose label was predicted correctly."""

import argparse
import json

import anndata as ad
import numpy as np

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input_solution", default="output/python/solution.anndata.zarr")
parser.add_argument("--input_prediction", default="output/python/logistic_regression/prediction.anndata.zarr")
parser.add_argument("--output", default="output/python/logistic_regression/accuracy.score.json")
args = parser.parse_args()

print("Reading input files", flush=True)
input_solution = ad.read_zarr(args.input_solution)
input_prediction = ad.read_zarr(args.input_prediction)

if not (input_prediction.obs_names == input_solution.obs_names).all():
  raise ValueError("Prediction and solution have different cells, or in a different order")

print("Computing metric", flush=True)
label = input_solution.obs["label"].astype(str).to_numpy()
label_pred = input_prediction.obs["label_pred"].astype(str).to_numpy()
accuracy = np.mean(label == label_pred)

print("Writing output file", flush=True)
# one metric script can compute several metrics, hence the lists
output = {
  "dataset_id": input_prediction.uns["dataset_id"],
  "normalization_id": input_prediction.uns["normalization_id"],
  "method_id": input_prediction.uns["method_id"],
  "metric_ids": ["accuracy"],
  "metric_values": [float(accuracy)],
}
with open(args.output, "w") as f:
  json.dump(output, f, indent=2)
