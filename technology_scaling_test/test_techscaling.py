import csv
import unittest
from itertools import chain
from os.path import join

import techscaling as ts


class TestTechScaling(unittest.TestCase):
    def testTechScaling(self):
        class Settings(object):
            def __init__(self):
                self.input_dir = "technology_scaling_test/parameters"
                self.script_dir = "technology_scaling_scripts"
                self.working_dir = "technology_scaling_test"
                self.cur_working_dir = "technology_scaling_test/t46"

                self.baseyear = 19
                self.base_working_dir = "technology_scaling_test/t19"
                self.curyear = 46

                self.importer_string = "%Importers"
                self.exporter_string = "%Exporters"

        ts.create_acttot_techopt(Settings(), lambda: ts.connect_to_sqlite("test_techscaling"))

        expected_acttot = read_acttot(join("technology_scaling_test", "t46", "ExpectedActivityTotalsW.csv"))
        actual_acttot = read_acttot(join("technology_scaling_test", "t46", "ActivityTotalsW.csv"))
        self.assertActivityTotalsEqual(expected_acttot, actual_acttot)

        expected_techopt = read_techopt(join("technology_scaling_test", "t46", "ExpectedTechnologyOptionsW.csv"))
        actual_techopt = read_techopt(join("technology_scaling_test", "t46", "TechnologyOptionsW.csv"))
        self.assertTechnologyOptionsEqual(expected_techopt, actual_techopt)

    def assertActivityTotalsEqual(self, expected, actual, abs_tolerance=1e-7, rel_tolerance=1e-7):
        for act in chain(expected.iterkeys(), actual.iterkeys()):
            self.assertIn(act, expected, "Activity {!r} is missing from expected".format(act))
            self.assertIn(act, actual, "Activity {!r} is missing from actual".format(act))

            expected_amt, actual_amt = expected[act], actual[act]
            self.assertCloseEnough(
                expected_amt, actual_amt, abs_tolerance, rel_tolerance,
                "activity {!r}".format(act)
            )

    def assertTechnologyOptionsEqual(self, expected, actual, abs_tolerance=1e-7, rel_tolerance=1e-7):
        for key in chain(expected.iterkeys(), actual.iterkeys()):
            act, opt = key
            self.assertIn(key, expected, "Option {!r} of activity {!r} is missing from expected".format(opt, act))
            self.assertIn(key, actual, "Option {!r} of activity {!r} is missing from actual".format(opt, act))

            expected_coeffs, actual_coeffs = expected[key], actual[key]
            for put in chain(expected_coeffs, actual_coeffs):
                self.assertIn(put, expected_coeffs, "Activity {!r} is missing from expected".format(put))
                self.assertIn(put, actual_coeffs, "Activity {!r} is missing from actual".format(put))

                expected_coeff, actual_coeff = expected_coeffs[put], actual_coeffs[put]
                self.assertCloseEnough(
                    expected_coeff, actual_coeff, abs_tolerance, rel_tolerance,
                    "activity {!r}, option {!r}, put {!r}".format(act, opt, put)
                )

    def assertCloseEnough(self, expected, actual, abs_tolerance, rel_tolerance, msg):
        tolerance = max(rel_tolerance * abs(expected + actual), abs_tolerance)
        self.assertAlmostEqual(
            expected, actual, delta=tolerance, msg="Values not equal for {} ({} vs {})".format(msg, expected, actual))


def read_acttot(fname):
    result = {}
    with open(fname, "rb") as inf:
        reader = csv.reader(inf)
        header = next(reader)
        act_col = header.index("Activity")
        amt_col = header.index("TotalAmount")
        for line in reader:
            result[line[act_col]] = float(line[amt_col])
    return result


def read_techopt(fname):
    result = {}
    with open(fname, "rb") as inf:
        reader = csv.reader(inf)
        header = next(reader)
        act_col = header.index("Activity")
        opt_col = header.index("OptionName")
        wt_col = header.index("OptionWeight")
        for line in reader:
            result[line[act_col], line[opt_col]] = {k: float(v) for k, v in zip(header[wt_col:], line[wt_col:])}
    return result
