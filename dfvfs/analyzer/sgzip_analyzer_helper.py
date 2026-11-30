"""The SGZIP format analyzer helper implementation."""

from dfvfs.analyzer import analyzer
from dfvfs.analyzer import analyzer_helper
from dfvfs.analyzer import specification
from dfvfs.lib import definitions


class SGZIPAnalyzerHelper(analyzer_helper.AnalyzerHelper):
    """SGZIP analyzer helper."""

    FORMAT_CATEGORIES = frozenset([definitions.FORMAT_CATEGORY_STORAGE_MEDIA_IMAGE])

    TYPE_INDICATOR = definitions.TYPE_INDICATOR_SGZIP

    def GetFormatSpecification(self):
        """Retrieves the format specification.

        Returns:
          FormatSpecification: format specification or None if the format cannot
              be defined by a specification object.
        """
        format_specification = specification.FormatSpecification(self.type_indicator)

        # SGZIP signature and the least significant byte of the block size,
        # which is 0 since the block size is a multiple of 1024.
        format_specification.AddNewSignature(b"sgz\x00", offset=0)

        return format_specification


analyzer.Analyzer.RegisterHelper(SGZIPAnalyzerHelper())
