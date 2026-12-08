"""Download the dataset from LaminDB to resources_test/, where process_dataset picks it up.

Run from the root of the repository, so that lamindb connects to the instance in
`.lamin/current_instance`:

    uv run scripts/fetch_dataset.py
"""

import shutil

import lamindb as ln

ln.connect("openproblems-bio/openproblems-staging")

# the mouse pancreas atlas test dataset, as in `info.test_resources` of the template
UID = "NcNUHGCs1hm3sYJ70005"
DEST = "resources_test/common/cxg_mouse_pancreas_atlas/dataset.anndata.zarr"

artifact = ln.Artifact.get(UID)
print(artifact.description)

# download to the lamindb cache, then copy to where process_dataset expects it.
# is_run_input=False: only read, don't record this download in the instance
path = artifact.cache(is_run_input=False)
shutil.copytree(path, DEST, dirs_exist_ok=True)
print(f"Copied to {DEST}")
