"""Content-addressed object storage"""

import hashlib
from pathlib import Path

from minigit.constants import MINIGIT_DIR, OBJECTS_DIR
from minigit.exceptions import CorruptedObjectError, MissingObjectError


def hash_bytes(data: bytes) -> str:
    """Return the SHA-256 hash of data as a hex string (everytime same size no matter the size of the data)"""
    return hashlib.sha256(data).hexdigest() #converting into 64-character hexadecimal string


#obj_hash takes first two characters of the hash and uses them as a directory name, and the remaining characters as the filename
def object_path(repo_root: Path, obj_hash: str) -> Path:
    """Return the path where an object with the given hash is stored."""
    return repo_root / MINIGIT_DIR / OBJECTS_DIR / obj_hash[:2] / obj_hash[2:] #00 - FF (256 directories)

#repo_root is the root directory of the repository
def store_object(repo_root: Path, data: bytes) -> str:
    """Store data as an object and return its hash. Existing objects are not rewritten."""
    
    #hash the data to get the object hash
    obj_hash = hash_bytes(data)

    #get the path where the object should be stored
    path = object_path(repo_root, obj_hash)

    #duplicate objects which are not rewritten
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data) #write the data
    return obj_hash

#after reading the object, it verifies that the content matches its hash
def read_object(repo_root: Path, obj_hash: str) -> bytes:
    """Read an object and verify that its content matches its hash."""
    path = object_path(repo_root, obj_hash)
    if not path.exists():
        raise MissingObjectError(f"Object {obj_hash} is missing") #commit object is missing
    data = path.read_bytes()
    if hash_bytes(data) != obj_hash:
        raise CorruptedObjectError(f"Object {obj_hash} is corrupted") #if the content does not match its hash, it raises a CorruptedObjectError
    return data

#checks if an object with the given hash is stored in the repository
def object_exists(repo_root: Path, obj_hash: str) -> bool:
    """Return True if an object with the given hash is stored."""
    return object_path(repo_root, obj_hash).is_file()