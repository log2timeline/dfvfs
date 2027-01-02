"""The SGZIP format analyzer helper implementation."""

import os

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.lib import definitions


class SGZIPAnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """SGZIP analyzer helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_STORAGE_MEDIA_IMAGE])

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SGZIP

    _FILE_SIGNATURE = b"sgz"

    _COMPRESSION_METHOD = b"gzip"

    _INDEX_SIGNATURE = b"sgzidx"

    _FILE_HEADER_SIZE = 11

    _INDEX_ENTRY_SIZE = 8

    _INDEX_FOOTER_SIZE = 10

    # An image contains at least a file header, an index entry and an index footer.
    _MINIMUM_FILE_SIZE = _FILE_HEADER_SIZE + _INDEX_ENTRY_SIZE + _INDEX_FOOTER_SIZE

    def AnalyzeFileObject(self, file_object):
        """Determines if a file-like object contains a SGZIP image.

        Note that a format specification is not used, since pysigscan fails to scan
        any file if the signature of the index footer, at offset -6, is combined with
        the signatures at offset -512 of other formats.

        Args:
          file_object (FileIO): file-like object.

        Returns:
          str: type indicator if the file-like object contains a supported format
              or None otherwise.
        """
        file_size = file_object.get_size()
        if file_size is None or file_size < self._MINIMUM_FILE_SIZE:
            return None

        file_object.seek(0, os.SEEK_SET)
        file_header = file_object.read(self._FILE_HEADER_SIZE)
        if not file_header.startswith(self._FILE_SIGNATURE):
            return None

        if not file_header.endswith(self._COMPRESSION_METHOD):
            return None

        file_object.seek(file_size - len(self._INDEX_SIGNATURE), os.SEEK_SET)
        if file_object.read(len(self._INDEX_SIGNATURE)) != self._INDEX_SIGNATURE:
            return None

        return self.type_indicator


analyzer.Analyzer.RegisterHelper(SGZIPAnalyzerHelper())
