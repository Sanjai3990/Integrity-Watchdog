import hashlib
import os
import zipfile
import tempfile
import json

def _build_manifest_from_zip(zip_path):
    """Helper function to create a dictionary of {filepath: hash} from a zip file."""
    hashes = {}
    with zipfile.ZipFile(zip_path, 'r') as zip_ref:
        with tempfile.TemporaryDirectory() as temp_dir:
            zip_ref.extractall(temp_dir)
            for root, _, files in os.walk(temp_dir):
                for name in files:
                    file_path = os.path.join(root, name)
                    relative_path = os.path.relpath(file_path, temp_dir).replace('\\', '/')
                    with open(file_path, 'rb') as f:
                        file_stream = f.read()
                        hashes[relative_path] = hashlib.sha256(file_stream).hexdigest()
    return hashes

def compare_folders(original_zip_path, received_zip_path):
    """Compares two zip files and returns a detailed report of changes."""
    original_manifest = _build_manifest_from_zip(original_zip_path)
    received_manifest = _build_manifest_from_zip(received_zip_path)

    original_files = set(original_manifest.keys())
    received_files = set(received_manifest.keys())

    # Find created and deleted files by comparing the set of filenames
    created_files = list(received_files - original_files)
    deleted_files = list(original_files - received_files)
    
    # Find modified files by checking hashes of common files
    modified_files = []
    common_files = original_files.intersection(received_files)
    for filename in common_files:
        if original_manifest[filename] != received_manifest[filename]:
            modified_files.append(filename)
            
    return {
        "modified": sorted(modified_files),
        "created": sorted(created_files),
        "deleted": sorted(deleted_files)
    }

# We still need a way to get a single hash for the database record
def get_folder_hash(zip_path):
    """Creates a single hash for an entire folder for initial record-keeping."""
    manifest = _build_manifest_from_zip(zip_path)
    sorted_manifest = sorted(manifest.items())
    manifest_string = json.dumps(sorted_manifest, separators=(',', ':'))
    return hashlib.sha256(manifest_string.encode('utf-8')).hexdigest()

def get_file_hash(file_stream):
    """Calculates hash for a single file stream."""
    sha256_hash = hashlib.sha256()
    for byte_block in iter(lambda: file_stream.read(4096), b""):
        sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()