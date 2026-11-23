__version__ = "0.2.0"

from .constants import (
    COMPANION_PHOTO_EXTS,
    DUPE_RE,
    EDITED_SUFFIXES,
    MEDIA_EXTENSIONS,
    SKIP_FILENAMES,
    TEST_FOLDER_NAME,
)
from .exiftool import ExiftoolProcess, batch_read_processed, build_exiftool_args, _to_utc_str
from .file_type import _effective_path, _magic_type, get_file_type
from .filename_parser import parse_media_filename
from .json_matching import SUPPL_SUFFIXES, _strip_json_suffix, build_json_index, find_json
from .metadata_parser import _local_datetime, is_valid_gps, parse_metadata
from .models import JsonIndex, MatchResult, MediaFile, ParsedMetadata
from .processor import process_folder
from .scanner import load_retry_files, scan_folder
from .cli import main
