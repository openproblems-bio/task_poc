"""Predict cell type labels with a logistic regression on the PCA embedding."""

import argparse

import anndata as ad
import sklearn.linear_model

METHOD_ID = "logistic_regression"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--input_train", default="output/python/train.anndata.zarr")
parser.add_argument("--input_test", default="output/python/test.anndata.zarr")
parser.add_argument("--output", default=f"output/python/{METHOD_ID}/prediction.anndata.zarr")
parser.add_argument(
  "--inverse_regularization_strength",
  type=float,
  default=1.0,
  help="`C` in scikit-learn. Smaller values mean stronger regularization.",
)
args = parser.parse_args()

print("Reading input files", flush=True)
input_train = ad.read_zarr(args.input_train)
input_test = ad.read_zarr(args.input_test)

print("Training model", flush=True)
classifier = sklearn.linear_model.LogisticRegression(C=args.inverse_regularization_strength)
classifier.fit(input_train.obsm["X_pca"], input_train.obs["label"].astype(str))

print("Generating predictions", flush=True)
label_pred = classifier.predict(input_test.obsm["X_pca"])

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
