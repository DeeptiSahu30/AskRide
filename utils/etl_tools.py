import os
import requests
import pandas as pd


SKIP_DIRS = {".git", ".venv", "venv", "__pycache__", "node_modules"}
DATA_EXTENSIONS = (".csv", ".json", ".parquet")


class ETLTools:

    def __init__(self):
        pass

    def project_root(self) -> str:
        return os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))

    def resolve_path(self, path: str) -> str:
        """Turn a relative path into one based on the project root."""
        if os.path.isabs(path):
            return path
        return os.path.join(self.project_root(), path)

    def list_data_files(self) -> list:
        """List the data files in the project, as paths relative to the project root."""
        found = []
        for dirpath, dirnames, filenames in os.walk(self.project_root()):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            for name in filenames:
                if name.lower().endswith(DATA_EXTENSIONS):
                    full = os.path.join(dirpath, name)
                    found.append(os.path.relpath(full, self.project_root()).replace("\\", "/"))
        return sorted(found)

    def find_input_file(self, path: str):
        """
        Find the file the user meant, even if the LLM dropped the folder.
        Checks the path as given, then data/<name>, then anywhere in the project.
        Returns the full path, or None if nothing matches.
        """
        if not path or not path.strip():
            return None

        cleaned = path.strip().replace("\\", "/")

        direct = self.resolve_path(cleaned)
        if os.path.isfile(direct):
            return direct

        name = os.path.basename(cleaned)
        in_data = self.resolve_path(os.path.join("data", name))
        if os.path.isfile(in_data):
            return in_data

        for rel in self.list_data_files():
            if os.path.basename(rel).lower() == name.lower():
                return self.resolve_path(rel)

        return None

    def extract_load(self, url: str, output_folder: str, format: str):
        """Extract data from an API URL and save it to output_folder."""

        output_folder = self.resolve_path(output_folder)

        try:
            response = requests.get(url, timeout=30)
            response.raise_for_status()
            data = response.json()

            if format not in ("csv", "json", "parquet"):
                return f"Unsupported format: {format}"

            filename = os.path.join(output_folder, f"extracted_data.{format}")
            os.makedirs(output_folder, exist_ok=True)

            df = pd.json_normalize(data["results"])
            if format == "csv":
                df.to_csv(filename, index=False)
            elif format == "json":
                df.to_json(filename, orient="records", lines=True)
            elif format == "parquet":
                df.to_parquet(filename, index=False)

            return f"Data successfully extracted and saved to {filename}"

        except requests.exceptions.RequestException as e:
            return f"Failed to extract data: {e}"
        except KeyError:
            return "Failed to extract data: the API response has no 'results' field."

    def transform_load_context(self, file_path: str):
        """Read the first 3 rows of a file so the LLM can see the data's shape."""

        if not os.path.isfile(file_path):
            return f"File not found: {file_path}"

        file_extension = os.path.splitext(file_path)[1].lower()
        if file_extension == ".csv":
            df = pd.read_csv(file_path)
        elif file_extension == ".json":
            df = pd.read_json(file_path, lines=True)
        elif file_extension == ".parquet":
            df = pd.read_parquet(file_path)
        else:
            return f"Unsupported file format: {file_extension}"

        return str(df.head(3))

    def execute_code(self, code: str):
        """Run the generated pandas code and return a status message."""

        try:
            exec(code, {"__builtins__": __builtins__})
            return "Code executed successfully."
        except Exception as e:
            return f"Failed to execute code: {e}"


if __name__ == "__main__":
    obj = ETLTools()
    print(obj.list_data_files())
    print(obj.find_input_file("rides.csv"))