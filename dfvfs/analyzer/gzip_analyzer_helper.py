"""The GZIP format analyzer helper implementation."""

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.lib import definitions


class GzipAnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """GZIP analyzer helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_COMPRESSED_STREAM])

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_GZIP

    def GetFormatSpecification(self):
        """Retrieves the format specification.

        Returns:
          FormatSpecification: format specification or None if the format cannot
              be defined by a specification object.
        """
        format_specification = specification.FormatSpecification(self.type_indicator)

        # GZIP file signature, deflate compression method and flags without any
        # of the reserved flags (0xe0) set.
        for flags in range(0x20):
            format_specification.AddNewSignature(
                b"".join([b"\x1f\x8b\x08", bytes([flags])]), offset=0
            )

        return format_specification


analyzer.Analyzer.RegisterHelper(GzipAnalyzerHelper())
