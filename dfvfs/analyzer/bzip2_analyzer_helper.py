"""The BZIP2 format analyzer helper implementation."""

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.lib import definitions


class BZIP2AnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """BZIP2 analyzer helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_COMPRESSED_STREAM])

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_BZIP2

    def GetFormatSpecification(self):
        """Retrieves the format specification.

        Returns:
          FormatSpecification: format specification or None if the format cannot
              be defined by a specification object.
        """
        format_specification = specification.FormatSpecification(self.type_indicator)

        # BZIP2 compressed stream signature: 'BZh'[1-9] followed by the 6-byte
        # compressed block magic or end-of-stream magic.
        for block_size in range(ord("1"), ord("9") + 1):
            header_prefix = b"BZh" + bytes([block_size])
            format_specification.AddNewSignature(
                header_prefix + b"\x31\x41\x59\x26\x53\x59", offset=0
            )
            format_specification.AddNewSignature(
                header_prefix + b"\x17\x72\x45\x38\x50\x90", offset=0
            )

        return format_specification


analyzer.Analyzer.RegisterHelper(BZIP2AnalyzerHelper())
