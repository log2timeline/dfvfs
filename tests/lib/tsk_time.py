#!/usr/bin/env python3
"""Tests for the SleuthKit (TSK) timestamp."""

import decimal
import unittest

from dfdatetime import definitions as dfdatetime_definitions

from dfvfs.lib import tsk_time


class TSKTimeTest(unittest.TestCase):
    """Tests for the SleuthKit timestamp."""

    # pylint: disable=protected-access

    def testGetNormalizedTimestamp(self):
        """Tests the _GetNormalizedTimestamp function."""
        fraction_of_second = 546875000

        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=fraction_of_second, timestamp=1281643591
        )
        normalized_timestamp = tsk_time_object._GetNormalizedTimestamp()
        self.assertEqual(normalized_timestamp, decimal.Decimal("1281643591.546875"))

        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=fraction_of_second,
            time_zone_offset=60,
            timestamp=1281643591,
        )
        normalized_timestamp = tsk_time_object._GetNormalizedTimestamp()
        self.assertEqual(normalized_timestamp, decimal.Decimal("1281639991.546875"))

        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=fraction_of_second, timestamp=1281643591
        )
        tsk_time_object.time_zone_offset = 60

        normalized_timestamp = tsk_time_object._GetNormalizedTimestamp()
        self.assertEqual(normalized_timestamp, decimal.Decimal("1281639991.546875"))

        tsk_time_object = tsk_time.TSKTime()

        normalized_timestamp = tsk_time_object._GetNormalizedTimestamp()
        self.assertIsNone(normalized_timestamp)

        # CopyToDateTimeString with fraction_of_second=None.
        tsk_time_no_fraction = tsk_time.TSKTime(timestamp=1281643591)
        self.assertEqual(
            tsk_time_no_fraction.CopyToDateTimeString(), "2010-08-12 20:06:31"
        )

        # CopyFromDateTimeString without nanoseconds (microseconds fallback).
        tsk_time_no_nanoseconds = tsk_time.TSKTime()
        tsk_time_no_nanoseconds.CopyFromDateTimeString("2010-08-12 21:06:31")
        self.assertEqual(tsk_time_no_nanoseconds.fraction_of_second, 0)

        # GetDate catches ValueError from _GetDateValues.
        tsk_time_bad_date = tsk_time.TSKTime(timestamp=-(10**18))
        self.assertEqual(tsk_time_bad_date.GetDate(), (None, None, None))

    def testCopyFromDateTimeString(self):
        """Tests the CopyFromDateTimeString function."""
        tsk_time_object = tsk_time.TSKTime()

        expected_fraction_of_second = 546875000

        tsk_time_object.CopyFromDateTimeString("2010-08-12 21:06:31.546875")
        self.assertEqual(tsk_time_object.timestamp, 1281647191)
        self.assertEqual(
            tsk_time_object.fraction_of_second, expected_fraction_of_second
        )
        tsk_time_object.CopyFromDateTimeString("2010-08-12 21:06:31.546875-01:00")
        self.assertEqual(tsk_time_object.timestamp, 1281647191)
        self.assertEqual(tsk_time_object._time_zone_offset, -60)

        tsk_time_object.CopyFromDateTimeString("2010-08-12 21:06:31.546875+01:00")
        self.assertEqual(tsk_time_object._timestamp, 1281647191)
        self.assertEqual(tsk_time_object._time_zone_offset, 60)

    def testCopyToDateTimeString(self):
        """Tests the CopyToDateTimeString function."""
        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=546875000, timestamp=1281643591
        )
        date_time_string = tsk_time_object.CopyToDateTimeString()
        self.assertEqual(date_time_string, "2010-08-12 20:06:31.546875000")

        tsk_time_object = tsk_time.TSKTime()

        date_time_string = tsk_time_object.CopyToDateTimeString()
        self.assertIsNone(date_time_string)

        # NTFS precision (100ns) converts nanoseconds to 7-digit 100ns ticks.
        ntfs_tsk_time = tsk_time.TSKTime(
            fraction_of_second=5000000,
            precision=dfdatetime_definitions.PRECISION_100_NANOSECONDS,
            timestamp=1281643591,
        )
        self.assertEqual(
            ntfs_tsk_time.CopyToDateTimeString(), "2010-08-12 20:06:31.0050000"
        )

        ntfs_tsk_time_tiny = tsk_time.TSKTime(
            fraction_of_second=100,
            precision=dfdatetime_definitions.PRECISION_100_NANOSECONDS,
            timestamp=1281643591,
        )
        self.assertEqual(
            ntfs_tsk_time_tiny.CopyToDateTimeString(), "2010-08-12 20:06:31.0000001"
        )

        # Out-of-range timestamp and out-of-bounds fraction_of_second return None.
        out_of_range = tsk_time.TSKTime(timestamp=-(10**18))
        self.assertIsNone(out_of_range.CopyToDateTimeString())

        bad_fraction = tsk_time.TSKTime(
            fraction_of_second=10**9,
            precision=dfdatetime_definitions.PRECISION_1_NANOSECOND,
            timestamp=1281643591,
        )
        self.assertIsNone(bad_fraction.CopyToDateTimeString())

        neg_fraction = tsk_time.TSKTime(
            fraction_of_second=-1,
            precision=dfdatetime_definitions.PRECISION_1_NANOSECOND,
            timestamp=1281643591,
        )
        self.assertIsNone(neg_fraction.CopyToDateTimeString())

        # PRECISION_1_SECOND omits fractional seconds; ms/us precision format cleanly.
        sec_time = tsk_time.TSKTime(
            fraction_of_second=0,
            precision=dfdatetime_definitions.PRECISION_1_SECOND,
            timestamp=1281643591,
        )
        self.assertEqual(sec_time.CopyToDateTimeString(), "2010-08-12 20:06:31")

        ms_time = tsk_time.TSKTime(
            fraction_of_second=123456789,
            precision=dfdatetime_definitions.PRECISION_1_MILLISECOND,
            timestamp=1281643591,
        )
        self.assertEqual(ms_time.CopyToDateTimeString(), "2010-08-12 20:06:31.123")

        us_time = tsk_time.TSKTime(
            fraction_of_second=123456789,
            precision=dfdatetime_definitions.PRECISION_1_MICROSECOND,
            timestamp=1281643591,
        )
        self.assertEqual(us_time.CopyToDateTimeString(), "2010-08-12 20:06:31.123456")

    def testCopyToSerializableDict(self):
        """Test the CopyToSerializableDict function."""
        fraction_of_second = 546875000

        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=fraction_of_second, timestamp=1281643591
        )
        expected_serializable_dict = {
            "__class_name__": "TSKTime",
            "__type__": "DateTimeValues",
            "fraction_of_second": fraction_of_second,
            "timestamp": 1281643591,
        }
        serializable_dict = tsk_time_object.CopyToSerializableDict()
        self.assertEqual(serializable_dict, expected_serializable_dict)

    def testGetDate(self):
        """Tests the GetDate function."""
        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=546875000, timestamp=1281643591
        )
        date_tuple = tsk_time_object.GetDate()
        self.assertEqual(date_tuple, (2010, 8, 12))

        tsk_time_object = tsk_time.TSKTime()

        date_tuple = tsk_time_object.GetDate()
        self.assertEqual(date_tuple, (None, None, None))

    def testGetPlasoTimestamp(self):
        """Tests the GetPlasoTimestamp function."""
        tsk_time_object = tsk_time.TSKTime(
            fraction_of_second=546875000, timestamp=1281643591
        )
        micro_posix_timestamp = tsk_time_object.GetPlasoTimestamp()
        self.assertEqual(micro_posix_timestamp, 1281643591546875)

        tsk_time_object = tsk_time.TSKTime()

        micro_posix_timestamp = tsk_time_object.GetPlasoTimestamp()
        self.assertIsNone(micro_posix_timestamp)


if __name__ == "__main__":
    unittest.main()
