#!/usr/bin/env python3
"""Tests for the encrypted stream file-like object."""

import os
import unittest

from dfvfs.file_io import encrypted_stream_io
from dfvfs.lib import definitions
from dfvfs.lib import errors
from dfvfs.path import factory as path_spec_factory
from dfvfs.resolver import context
from dfvfs.resolver import resolver

from tests.file_io import test_lib


class AESEncryptedStreamWithKeyChainTest(test_lib.PaddedSyslogTestCase):
    """Tests the AES encrypted stream file-like object.

    The credentials are passed via the key chain.
    """

    # pylint: disable=protected-access

    _AES_KEY = b"This is a key123"
    _AES_MODE = definitions.ENCRYPTION_MODE_CBC
    _AES_IV = b"This is an IV456"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.aes"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encrypted_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            parent=test_os_path_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "key", self._AES_KEY
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "initialization_vector", self._AES_IV
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "cipher_mode", self._AES_MODE
        )
        self.padding_size = 1

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10 - self.padding_size, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetSizeIsConstantTime(self):
        """Tests get_size computes decrypted length without reading parent data."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()
        try:
            # pylint: disable=protected-access
            original_read = file_object._file_object.read

            def _FailRead(_size=None):
                """Fails if get_size reads parent bytes."""
                raise AssertionError("get_size should not read parent stream.")

            setattr(file_object._file_object, "read", _FailRead)
            try:
                self.assertEqual(
                    file_object.get_size(), file_object._file_object.get_size()
                )
            finally:
                setattr(file_object._file_object, "read", original_read)
        finally:
            file_object.close()

        # Failed _GetTransformer() during backward seek/realign clears stale
        # output buffers so retry read() does not serve later-offset bytes.
        rewind_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        setattr(rewind_file, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        rewind_file.Open()
        try:
            rewind_file.seek(128, os.SEEK_SET)
            self.assertEqual(len(rewind_file.read(16)), 16)

            def _FailGetTransformer():
                """Simulates missing credentials on rewind."""
                raise OSError("missing key")

            setattr(rewind_file, "_GetTransformer", _FailGetTransformer)
            rewind_file.seek(0, os.SEEK_SET)
            with self.assertRaises(OSError):
                rewind_file.read(16)
            with self.assertRaises(OSError):
                rewind_file.read(16)
        finally:
            rewind_file.close()


class AESEncryptedStreamTest(test_lib.PaddedSyslogTestCase):
    """The unit test for a AES encrypted stream file-like object.

    The credentials are passed via the path specification.
    """

    # pylint: disable=protected-access

    _AES_CIPHER_MODE = definitions.ENCRYPTION_MODE_CBC
    _AES_INITIALIZATION_VECTOR = b"This is an IV456"
    _AES_KEY = b"This is a key123"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.aes"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encrypted_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=self._AES_CIPHER_MODE,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=self._AES_INITIALIZATION_VECTOR,
            key=self._AES_KEY,
            parent=test_os_path_spec,
        )
        self.padding_size = 1

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10 - self.padding_size, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetSizeIsConstantTime(self):
        """Tests get_size computes decrypted length without reading parent data."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()
        try:
            # pylint: disable=protected-access
            original_read = file_object._file_object.read

            def _FailRead(_size=None):
                """Fails if get_size reads parent bytes."""
                raise AssertionError("get_size should not read parent stream.")

            setattr(file_object._file_object, "read", _FailRead)
            try:
                self.assertEqual(
                    file_object.get_size(), file_object._file_object.get_size()
                )
            finally:
                setattr(file_object._file_object, "read", original_read)
        finally:
            file_object.close()

        # Failed _GetTransformer() during backward seek/realign clears stale
        # output buffers so retry read() does not serve later-offset bytes.
        rewind_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        setattr(rewind_file, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        rewind_file.Open()
        try:
            rewind_file.seek(128, os.SEEK_SET)
            self.assertEqual(len(rewind_file.read(16)), 16)

            def _FailGetTransformer():
                """Simulates missing credentials on rewind."""
                raise OSError("missing key")

            setattr(rewind_file, "_GetTransformer", _FailGetTransformer)
            rewind_file.seek(0, os.SEEK_SET)
            with self.assertRaises(OSError):
                rewind_file.read(16)
            with self.assertRaises(OSError):
                rewind_file.read(16)
        finally:
            rewind_file.close()

    def testSmallBufferAndErrors(self):
        """Tests SetDecryptedStreamSize, small buffer reads, and errors."""
        # Missing parent path spec.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=self._AES_CIPHER_MODE,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=self._AES_INITIALIZATION_VECTOR,
            key=self._AES_KEY,
            parent=self._encrypted_stream_path_spec.parent,
        )
        test_path_spec.parent = None
        test_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        # Missing encryption_method attribute.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=self._AES_CIPHER_MODE,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=self._AES_INITIALIZATION_VECTOR,
            key=self._AES_KEY,
            parent=self._encrypted_stream_path_spec.parent,
        )
        test_path_spec.encryption_method = None
        test_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, test_path_spec
        )
        with self.assertRaises(errors.PathSpecError):
            test_file.Open()

        # Unknown encryption_method raises PathSpecError on Open().
        unknown_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method="unknown_encryption",
            parent=self._encrypted_stream_path_spec.parent,
        )
        with self.assertRaises(errors.PathSpecError):
            encrypted_stream_io.EncryptedStream(
                self._resolver_context, unknown_path_spec
            ).Open()

        # Invalid decrypter credentials raise OSError.
        test_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            cipher_mode=self._AES_CIPHER_MODE,
            encryption_method=definitions.ENCRYPTION_METHOD_AES,
            initialization_vector=b"short",
            key=self._AES_KEY,
            parent=self._encrypted_stream_path_spec.parent,
        )
        test_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, test_path_spec
        )
        test_file.Open()
        try:
            with self.assertRaises(OSError):
                test_file.read(4)
        finally:
            test_file.close()

        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        with self.assertRaises(OSError):
            file_object.read(1)
        with self.assertRaises(OSError):
            file_object.seek(0)
        with self.assertRaises(OSError):
            file_object.get_offset()
        with self.assertRaises(OSError):
            file_object.get_size()

        with self.assertRaises(ValueError):
            file_object.SetDecryptedStreamSize(-1)

        setattr(file_object, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        file_object.Open()
        try:
            with self.assertRaises(OSError):
                file_object.SetDecryptedStreamSize(100)

            expected_data = file_object.read()
            self.assertEqual(len(expected_data), file_object.get_size())

            file_object.seek(0, os.SEEK_SET)
            self.assertEqual(file_object.read(0), b"")

            file_object.seek(177, os.SEEK_CUR)
            self.assertEqual(file_object.read(5), b"53:01")

            file_object.seek(200, os.SEEK_SET)
            self.assertEqual(file_object.read(300), expected_data[200:500])

            # Read straddling a 64-byte buffer boundary with size < 64.
            file_object.seek(50, os.SEEK_SET)
            self.assertEqual(file_object.read(30), expected_data[50:80])

            file_object.seek(file_object.get_size() + 5, os.SEEK_SET)
            self.assertEqual(file_object.read(5), b"")

            file_object._current_offset = -1
            with self.assertRaises(OSError):
                file_object.read(1)
            with self.assertRaises(OSError):
                file_object.seek(0)
            file_object._current_offset = 0

            file_object._stream_size = -1
            with self.assertRaises(OSError):
                file_object.read(1)
        finally:
            file_object.close()

        # Test SetDecryptedStreamSize with a valid value before Open.
        sized_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        sized_file.SetDecryptedStreamSize(1247)
        sized_file.Open()
        try:
            self.assertEqual(sized_file.get_size(), 1247)
            self.assertEqual(len(sized_file.read(-1)), 1247)
        finally:
            sized_file.close()

        # Oversized SetDecryptedStreamSize terminates cleanly at EOF without looping.
        oversized_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        oversized_file.SetDecryptedStreamSize(5000)
        oversized_file.Open()
        try:
            data = oversized_file.read()
            self.assertEqual(len(data), 1248)
            self.assertEqual(oversized_file.get_offset(), 1248)
        finally:
            oversized_file.close()


class BlowfishEncryptedStreamWithKeyChainTest(test_lib.PaddedSyslogTestCase):
    """Tests the Blowfish encrypted stream file-like object.

    The credentials are passed via the key chain.
    """

    _BLOWFISH_KEY = b"This is a key123"
    _BLOWFISH_MODE = definitions.ENCRYPTION_MODE_CBC
    _BLOWFISH_IV = b"This IV!"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.blowfish"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encrypted_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method=definitions.ENCRYPTION_METHOD_BLOWFISH,
            parent=test_os_path_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "key", self._BLOWFISH_KEY
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "initialization_vector", self._BLOWFISH_IV
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "cipher_mode", self._BLOWFISH_MODE
        )
        self.padding_size = 1

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10 - self.padding_size, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetSizeIsConstantTime(self):
        """Tests get_size computes decrypted length without reading parent data."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()
        try:
            # pylint: disable=protected-access
            original_read = file_object._file_object.read

            def _FailRead(_size=None):
                """Fails if get_size reads parent bytes."""
                raise AssertionError("get_size should not read parent stream.")

            setattr(file_object._file_object, "read", _FailRead)
            try:
                self.assertEqual(
                    file_object.get_size(), file_object._file_object.get_size()
                )
            finally:
                setattr(file_object._file_object, "read", original_read)
        finally:
            file_object.close()

        # Failed _GetTransformer() during backward seek/realign clears stale
        # output buffers so retry read() does not serve later-offset bytes.
        rewind_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        setattr(rewind_file, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        rewind_file.Open()
        try:
            rewind_file.seek(128, os.SEEK_SET)
            self.assertEqual(len(rewind_file.read(16)), 16)

            def _FailGetTransformer():
                """Simulates missing credentials on rewind."""
                raise OSError("missing key")

            setattr(rewind_file, "_GetTransformer", _FailGetTransformer)
            rewind_file.seek(0, os.SEEK_SET)
            with self.assertRaises(OSError):
                rewind_file.read(16)
            with self.assertRaises(OSError):
                rewind_file.read(16)
        finally:
            rewind_file.close()


class DES3EncryptedStreamWithKeyChainTest(test_lib.PaddedSyslogTestCase):
    """Tests the Triple DES encrypted stream file-like object.

    The credentials are passed via the key chain.
    """

    _DES3_KEY = b"This is a key123"
    _DES3_MODE = definitions.ENCRYPTION_MODE_CBC
    _DES3_IV = b"This IV!"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.des3"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encrypted_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method=definitions.ENCRYPTION_METHOD_DES3,
            parent=test_os_path_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "key", self._DES3_KEY
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "initialization_vector", self._DES3_IV
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "cipher_mode", self._DES3_MODE
        )
        self.padding_size = 1

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10 - self.padding_size, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetSizeIsConstantTime(self):
        """Tests get_size computes decrypted length without reading parent data."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()
        try:
            # pylint: disable=protected-access
            original_read = file_object._file_object.read

            def _FailRead(_size=None):
                """Fails if get_size reads parent bytes."""
                raise AssertionError("get_size should not read parent stream.")

            setattr(file_object._file_object, "read", _FailRead)
            try:
                self.assertEqual(
                    file_object.get_size(), file_object._file_object.get_size()
                )
            finally:
                setattr(file_object._file_object, "read", original_read)
        finally:
            file_object.close()

        # Failed _GetTransformer() during backward seek/realign clears stale
        # output buffers so retry read() does not serve later-offset bytes.
        rewind_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        setattr(rewind_file, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        rewind_file.Open()
        try:
            rewind_file.seek(128, os.SEEK_SET)
            self.assertEqual(len(rewind_file.read(16)), 16)

            def _FailGetTransformer():
                """Simulates missing credentials on rewind."""
                raise OSError("missing key")

            setattr(rewind_file, "_GetTransformer", _FailGetTransformer)
            rewind_file.seek(0, os.SEEK_SET)
            with self.assertRaises(OSError):
                rewind_file.read(16)
            with self.assertRaises(OSError):
                rewind_file.read(16)
        finally:
            rewind_file.close()


class RC4EncryptedStreamWithKeyChainTest(test_lib.SyslogTestCase):
    """Tests the RC4 encrypted stream file-like object.

    The credentials are passed via the key chain.
    """

    _RC4_KEY = b"rc4test"

    def setUp(self):
        """Sets up the needed objects used throughout the test."""
        self._resolver_context = context.Context()
        test_path = self._GetTestFilePath(["syslog.rc4"])
        self._SkipIfPathNotExists(test_path)

        test_os_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_OS, location=test_path
        )
        self._encrypted_stream_path_spec = path_spec_factory.Factory.NewPathSpec(
            definitions.TYPE_INDICATOR_ENCRYPTED_STREAM,
            encryption_method=definitions.ENCRYPTION_METHOD_RC4,
            parent=test_os_path_spec,
        )
        resolver.Resolver.key_chain.SetCredential(
            self._encrypted_stream_path_spec, "key", self._RC4_KEY
        )

    def tearDown(self):
        """Cleans up the needed objects used throughout the test."""
        self._resolver_context.Empty()

    def testOpenCloseFileObject(self):
        """Test the open and close functionality using a file-like object."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testOpenClosePathSpec(self):
        """Test the open and close functionality using a path specification."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestGetSizeFileObject(file_object)

    def testSeek(self):
        """Test the seek functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestSeekFileObject(file_object)

        # TODO: Test SEEK_CUR after open.

        # Test SEEK_END after open.
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        file_object.seek(-10, os.SEEK_END)
        self.assertEqual(file_object.read(5), b"times")

    def testRead(self):
        """Test the read functionality."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()

        self._TestReadFileObject(file_object)

    def testGetSizeIsConstantTime(self):
        """Tests get_size computes decrypted length without reading parent data."""
        file_object = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        file_object.Open()
        try:
            # pylint: disable=protected-access
            original_read = file_object._file_object.read

            def _FailRead(_size=None):
                """Fails if get_size reads parent bytes."""
                raise AssertionError("get_size should not read parent stream.")

            setattr(file_object._file_object, "read", _FailRead)
            try:
                self.assertEqual(
                    file_object.get_size(), file_object._file_object.get_size()
                )
            finally:
                setattr(file_object._file_object, "read", original_read)
        finally:
            file_object.close()

        # Failed _GetTransformer() during backward seek/realign clears stale
        # output buffers so retry read() does not serve later-offset bytes.
        rewind_file = encrypted_stream_io.EncryptedStream(
            self._resolver_context, self._encrypted_stream_path_spec
        )
        setattr(rewind_file, "_ENCRYPTED_DATA_BUFFER_SIZE", 64)
        rewind_file.Open()
        try:
            rewind_file.seek(128, os.SEEK_SET)
            self.assertEqual(len(rewind_file.read(16)), 16)

            def _FailGetTransformer():
                """Simulates missing credentials on rewind."""
                raise OSError("missing key")

            setattr(rewind_file, "_GetTransformer", _FailGetTransformer)
            rewind_file.seek(0, os.SEEK_SET)
            with self.assertRaises(OSError):
                rewind_file.read(16)
            with self.assertRaises(OSError):
                rewind_file.read(16)
        finally:
            rewind_file.close()


if __name__ == "__main__":
    unittest.main()
