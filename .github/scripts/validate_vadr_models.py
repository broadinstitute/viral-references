#!/usr/bin/env python3
"""
Validate VADR model files by downloading, unpacking, and checking for required files.
"""

import sys
import csv
import re
import os
import tempfile
import tarfile
import zipfile
import requests
from urllib.parse import urlparse

def extract_mkey_value(vadr_opts):
    """Extract the mkey value from vadr_opts string."""
    if not vadr_opts:
        return None
    
    # Look for --mkey followed by a value
    match = re.search(r'--mkey\s+(\S+)', vadr_opts)
    if match:
        return match.group(1)
    return None

# Prefix that file-path arguments inside vadr_opts must use: pipelines unpack the
# model tarball and link its single top-level directory as ./vadr-models
VADR_MODELS_PREFIX = 'vadr-models/'

# blastn database files v-annotate.pl requires alongside an --r_file fasta (VADR 1.7.1+)
BLASTN_DB_SUFFIXES = ['.nhr', '.nin', '.nsq', '.ndb', '.not', '.nto', '.ntf']

def check_vadr_opts_syntax(vadr_opts):
    """Reject shell syntax in vadr_opts: pipelines may not pass it through a shell."""
    bad = [c for c in '$`;|&<>(){}\\\'"' if c in vadr_opts]
    if bad:
        raise ValueError(f"vadr_opts contains shell metacharacters {bad}: {vadr_opts!r}")

def extract_r_file_value(vadr_opts):
    """Extract the --r_file value from vadr_opts string (None if the option is absent)."""
    if not vadr_opts:
        return None
    tokens = vadr_opts.split()
    if '--r_file' not in tokens:
        return None
    idx = tokens.index('--r_file')
    if idx + 1 >= len(tokens) or tokens[idx + 1].startswith('-'):
        raise ValueError(f"--r_file is missing its file argument: {vadr_opts!r}")
    return tokens[idx + 1]

def find_base_dir(extract_dir):
    """Return the archive's single top-level directory (what pipelines link as vadr-models/)."""
    subdirs = [d for d in os.listdir(extract_dir) if os.path.isdir(os.path.join(extract_dir, d))]
    if not subdirs:
        raise FileNotFoundError(f"No subdirectories found in extracted archive")
    return os.path.join(extract_dir, subdirs[0])

def check_r_file(extract_dir, r_file_value):
    """Check that an --r_file path resolves inside the archive, with its blastn db files."""
    if not r_file_value:
        return
    if not r_file_value.startswith(VADR_MODELS_PREFIX):
        raise ValueError(f"--r_file must be a relative path starting with '{VADR_MODELS_PREFIX}': {r_file_value}")
    rel = r_file_value[len(VADR_MODELS_PREFIX):]
    if os.path.isabs(rel) or '..' in rel.split('/'):
        raise ValueError(f"--r_file must stay inside '{VADR_MODELS_PREFIX}': {r_file_value}")
    file_path = os.path.join(find_base_dir(extract_dir), rel)
    for sfx in [''] + BLASTN_DB_SUFFIXES:
        if not os.path.exists(file_path + sfx):
            raise FileNotFoundError(f"Missing --r_file file: {file_path + sfx}")
    print(f"Found --r_file and its blastn db files: {file_path}")

def download_file(url, dest_path):
    """Download a file from URL to destination path."""
    print(f"Downloading: {url}")
    
    response = requests.get(url, stream=True, timeout=30)
    response.raise_for_status()
    
    with open(dest_path, 'wb') as f:
        for chunk in response.iter_content(chunk_size=8192):
            f.write(chunk)
    
    print(f"Downloaded to: {dest_path}")

def extract_archive(archive_path, extract_dir):
    """Extract tar.gz or zip archive to directory."""
    print(f"Extracting: {archive_path}")
    
    if archive_path.endswith('.tar.gz') or archive_path.endswith('.tgz'):
        with tarfile.open(archive_path, 'r:gz') as tar:
            tar.extractall(extract_dir)
    elif archive_path.endswith('.zip'):
        with zipfile.ZipFile(archive_path, 'r') as zip_ref:
            zip_ref.extractall(extract_dir)
    else:
        raise ValueError(f"Unsupported archive format: {archive_path}")
    
    print(f"Extracted to: {extract_dir}")

def check_mkey_files(extract_dir, mkey_value, subdir=None):
    """Check if required mkey files exist in the extracted directory."""
    if not mkey_value:
        return  # No mkey specified, nothing to check
    
    # Start with the first (and likely only) subdirectory of extract_dir
    base_dir = find_base_dir(extract_dir)
    
    # If subdir is specified, go one level deeper
    if subdir:
        search_dir = os.path.join(base_dir, subdir)
        print(f"Checking for mkey files in: {search_dir}")
    else:
        search_dir = base_dir
        print(f"Checking for mkey files in: {search_dir}")
    
    for ext in ['.fa', '.minfo']:
        file_path = os.path.join(search_dir, mkey_value + ext)
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"Missing required file: {file_path}")
        print(f"Found required file: {file_path}")

def validate_vadr_models(tsv_file):
    """Validate VADR model files for each row in the TSV."""
    print(f"Validating VADR models: {tsv_file}")
    
    with open(tsv_file, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f, delimiter='\t')
        
        for row_num, row in enumerate(reader, start=2):
            # Skip empty rows
            if all(cell.strip() == '' for cell in row.values()):
                continue
            
            tax_id = row['tax_id'].strip()
            taxon_name = row.get('taxon_name', '').strip()
            vadr_opts = row['vadr_opts'].strip()
            tar_url = row['vadr_model_tar_url'].strip()
            tar_subdir = row.get('vadr_model_tar_subdir', '').strip()
            
            print(f"\n--- Validating row {row_num}: {tax_id} ({taxon_name}) ---")
            
            if not tar_url:
                raise ValueError(f"Empty tar_url for row {row_num}")
            
            check_vadr_opts_syntax(vadr_opts)

            # Extract mkey value
            mkey_value = extract_mkey_value(vadr_opts)
            if mkey_value:
                print(f"Found mkey value: {mkey_value}")
            else:
                print("No mkey value found in vadr_opts")
            
            # Create temporary directory for download and extraction
            with tempfile.TemporaryDirectory() as temp_dir:
                # Determine file extension from URL
                parsed_url = urlparse(tar_url)
                archive_path = os.path.join(temp_dir, os.path.basename(parsed_url.path))
                
                # Download the file
                download_file(tar_url, archive_path)
                
                # Extract the archive
                extract_dir = os.path.join(temp_dir, 'extracted')
                os.makedirs(extract_dir)
                
                extract_archive(archive_path, extract_dir)
                
                # Check for required mkey files
                check_mkey_files(extract_dir, mkey_value, tar_subdir)
                check_r_file(extract_dir, extract_r_file_value(vadr_opts))
            
            # Temporary directory is automatically cleaned up here
            print(f"Row {row_num} validation passed")
    
    print("\nAll VADR model validations passed")

def main():
    if len(sys.argv) != 2:
        print("Usage: python validate_vadr_models.py <tsv_file>")
        sys.exit(1)
    
    tsv_file = sys.argv[1]
    if not os.path.exists(tsv_file):
        raise FileNotFoundError(f"File not found: {tsv_file}")
    
    validate_vadr_models(tsv_file)

if __name__ == "__main__":
    main()