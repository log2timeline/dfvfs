"""The ZIP format analyzer helper implementation."""

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.lib import definitions


class ZipAnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """ZIP analyzer helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_ARCHIVE])

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_ZIP

    def GetFormatSpecification(self):
        """Retrieves the format specification.

        Returns:
          FormatSpecification: format specification or None if the format cannot
              be defined by a specification object.
        """
        format_specification = specification.FormatSpecification(self.type_indicator)

        # ZIP file signatures (local file header and empty archive EOCD).
        format_specification.AddNewSignature(b"PK\x03\x04", offset=0)
        format_specification.AddNewSignature(b"PK\x05\x06", offset=0)

        return format_specification


analyzer.Analyzer.RegisterHelper(ZipAnalyzerHelper())
