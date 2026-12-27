"""The format analyzer."""

import os

import pysigscan

from dfvfs.analyzer import specification
from dfvfs.lib import definitions
from dfvfs.resolver import resolver


class Analyzer:
    """Format analyzer."""

    _SCAN_BUFFER_SIZE = 33 * 1024

    _analyzer_helpers = {}

    # Cached (signature_scanner, specification_store, remainder_list) per
    # (format_category, preferred_back_ends).
    _category_caches = {}

    @classmethod
    def _FlushCache(cls, format_categories):
        """Flushes the cached objects for the specified format categories.

        Args:
          format_categories (set[str]): format categories.
        """
        keys_to_remove = [
            cache_key
            for cache_key in cls._category_caches
            if cache_key[0] in format_categories
        ]
        for cache_key in keys_to_remove:
            cls._category_caches.pop(cache_key, None)

    @classmethod
    def _GetEnabledHelpersKey(cls, format_category):
        """Retrieves a hashable snapshot of enabled helpers and back-ends.

        Args:
          format_category (str): format category.

        Returns:
          tuple: sorted enabled helper type indicators and preferred back-ends.
        """
        enabled_helpers = tuple(
            sorted(
                type_indicator
                for type_indicator, analyzer_helper in cls._analyzer_helpers.items()
                if format_category in analyzer_helper.format_categories
                and analyzer_helper.IsEnabled()
            )
        )
        preferred_back_ends = (
            definitions.PREFERRED_APM_BACK_END,
            definitions.PREFERRED_EXT_BACK_END,
            definitions.PREFERRED_FAT_BACK_END,
            definitions.PREFERRED_GPT_BACK_END,
            definitions.PREFERRED_HFS_BACK_END,
            definitions.PREFERRED_MBR_BACK_END,
            definitions.PREFERRED_NTFS_BACK_END,
        )
        return (enabled_helpers, preferred_back_ends)

    @classmethod
    def _GetSignatureScanner(cls, specification_store):
        """Initializes a signature scanner based on a specification store.

        Args:
          specification_store (FormatSpecificationStore): specification store.

        Returns:
          pysigscan.scanner: signature scanner.
        """
        signature_scanner = pysigscan.scanner()
        signature_scanner.set_scan_buffer_size(cls._SCAN_BUFFER_SIZE)

        for format_specification in specification_store.specifications:
            for signature in format_specification.signatures:
                pattern_offset = signature.offset

                if pattern_offset is None:
                    pattern_offset = 0
                    signature_flags = pysigscan.signature_flags.NO_OFFSET
                elif pattern_offset < 0:
                    pattern_offset *= -1
                    signature_flags = pysigscan.signature_flags.RELATIVE_FROM_END
                else:
                    signature_flags = pysigscan.signature_flags.RELATIVE_FROM_START

                signature_scanner.add_signature(
                    signature.identifier,
                    pattern_offset,
                    signature.pattern,
                    signature_flags,
                )

        return signature_scanner

    @classmethod
    def _GetSpecificationStore(cls, format_category):
        """Retrieves the specification store for specified format category.

        Args:
          format_category (str): format category.

        Returns:
          tuple[FormatSpecificationStore, list[AnalyzerHelper]]: a format
              specification store and remaining analyzer helpers that do not
              have a format specification.
        """
        specification_store = specification.FormatSpecificationStore()
        remainder_list = []

        for analyzer_helper in cls._analyzer_helpers.values():
            if not analyzer_helper.IsEnabled():
                continue

            if format_category in analyzer_helper.format_categories:
                format_specification = analyzer_helper.GetFormatSpecification()

                if format_specification is not None:
                    specification_store.AddSpecification(format_specification)
                else:
                    remainder_list.append(analyzer_helper)

        return specification_store, remainder_list

    @classmethod
    def _GetTypeIndicators(
        cls,
        signature_scanner,
        specification_store,
        remainder_list,
        path_spec,
        resolver_context=None,
    ):
        """Determines if a file contains a supported format types.

        Args:
          signature_scanner (pysigscan.scanner): signature scanner.
          specification_store (FormatSpecificationStore): specification store.
          remainder_list (list[AnalyzerHelper]): remaining analyzer helpers that
              do not have a format specification.
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        type_indicator_list = []

        file_object = resolver.Resolver.OpenFileObject(
            path_spec, resolver_context=resolver_context
        )
        original_offset = file_object.get_offset()
        try:
            scan_state = pysigscan.scan_state()

            signature_scanner.scan_file_object(scan_state, file_object)

            for scan_result in iter(scan_state.scan_results):
                format_specification = specification_store.GetSpecificationBySignature(
                    scan_result.identifier
                )
                if format_specification.identifier not in type_indicator_list:
                    type_indicator_list.append(format_specification.identifier)

            for analyzer_helper in remainder_list:
                file_object.seek(0, os.SEEK_SET)
                result = analyzer_helper.AnalyzeFileObject(file_object)

                if result is not None and result not in type_indicator_list:
                    type_indicator_list.append(result)
        finally:
            file_object.seek(original_offset, os.SEEK_SET)

        return type_indicator_list

    @classmethod
    def _GetTypeIndicatorsForCategory(
        cls, format_category, path_spec, resolver_context=None
    ):
        """Determines supported format type indicators for a format category.

        Args:
          format_category (str): format category.
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        cache_key = (format_category, cls._GetEnabledHelpersKey(format_category))
        cached = cls._category_caches.get(cache_key)
        if cached is None:
            specification_store, remainder_list = cls._GetSpecificationStore(
                format_category
            )
            signature_scanner = cls._GetSignatureScanner(specification_store)
            cached = (signature_scanner, specification_store, remainder_list)
            cls._category_caches[cache_key] = cached

        signature_scanner, specification_store, remainder_list = cached
        return cls._GetTypeIndicators(
            signature_scanner,
            specification_store,
            remainder_list,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def DeregisterHelper(cls, analyzer_helper):
        """Deregisters a format analyzer helper.

        Args:
          analyzer_helper (AnalyzerHelper): analyzer helper.

        Raises:
          KeyError: if analyzer helper object is not set for the corresponding
              type indicator.
        """
        if analyzer_helper.type_indicator not in cls._analyzer_helpers:
            raise KeyError(
                f"Analyzer helper object not set for type indicator: "
                f"{analyzer_helper.type_indicator:s}."
            )

        analyzer_helper = cls._analyzer_helpers[analyzer_helper.type_indicator]

        cls._FlushCache(analyzer_helper.format_categories)

        del cls._analyzer_helpers[analyzer_helper.type_indicator]

    @classmethod
    def GetArchiveTypeIndicators(cls, path_spec, resolver_context=None):
        """Determines if a file contains a supported archive types.

        Args:
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        return cls._GetTypeIndicatorsForCategory(
            definitions.FORMAT_CATEGORY_ARCHIVE,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def GetCompressedStreamTypeIndicators(cls, path_spec, resolver_context=None):
        """Determines if a file contains a supported compressed stream types.

        Args:
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        return cls._GetTypeIndicatorsForCategory(
            definitions.FORMAT_CATEGORY_COMPRESSED_STREAM,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def GetFileSystemTypeIndicators(cls, path_spec, resolver_context=None):
        """Determines if a file contains a supported file system types.

        Args:
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        return cls._GetTypeIndicatorsForCategory(
            definitions.FORMAT_CATEGORY_FILE_SYSTEM,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def GetStorageMediaImageTypeIndicators(cls, path_spec, resolver_context=None):
        """Determines if a file contains a supported storage media image types.

        Args:
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        return cls._GetTypeIndicatorsForCategory(
            definitions.FORMAT_CATEGORY_STORAGE_MEDIA_IMAGE,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def GetVolumeSystemTypeIndicators(cls, path_spec, resolver_context=None):
        """Determines if a file contains a supported volume system types.

        Args:
          path_spec (PathSpec): path specification.
          resolver_context (Optional[Context]): resolver context, where None
              represents the built-in context which is not multi process safe.

        Returns:
          list[str]: supported format type indicators.
        """
        return cls._GetTypeIndicatorsForCategory(
            definitions.FORMAT_CATEGORY_VOLUME_SYSTEM,
            path_spec,
            resolver_context=resolver_context,
        )

    @classmethod
    def RegisterHelper(cls, analyzer_helper):
        """Registers a format analyzer helper.

        Args:
          analyzer_helper (AnalyzerHelper): analyzer helper.

        Raises:
          KeyError: if analyzer helper object is already set for the corresponding
              type indicator.
        """
        if analyzer_helper.type_indicator in cls._analyzer_helpers:
            raise KeyError(
                f"Analyzer helper object already set for type indicator: "
                f"{analyzer_helper.type_indicator:s}."
            )

        cls._FlushCache(analyzer_helper.format_categories)

        cls._analyzer_helpers[analyzer_helper.type_indicator] = analyzer_helper
