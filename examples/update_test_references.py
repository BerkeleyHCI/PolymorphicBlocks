"""Utility script to update all the expected output reference files in the examples directory."""

if __name__ == "__main__":
    from pathlib import Path

    for toplevel_item in Path(__file__).parent.iterdir():
        if toplevel_item.is_dir():
            # prune references first, including deleting stale files
            for file in toplevel_item.iterdir():
                if file.is_file() and file.suffix == ".ref":
                    file.unlink()

            for file in toplevel_item.iterdir():
                if file.is_file() and file.suffix in (".net", ".csv"):
                    reference_file = toplevel_item / (file.name + ".ref")
                    file.rename(reference_file)
                    print(f"Updated {reference_file}")
