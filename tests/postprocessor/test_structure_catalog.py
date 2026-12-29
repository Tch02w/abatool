import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace as NS

import pytest

from modules.postprocessor.postprocess_execution import suggested_job_from_scan


@pytest.fixture
def scanner(monkeypatch):
    monkeypatch.setitem(sys.modules, "odbAccess", NS(openOdb=None))
    path = Path(__file__).parents[2] / "modules/postprocessor/abaqus_scripts/scan_odb_core.py"
    spec = importlib.util.spec_from_file_location("test_scan_core", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fake_odb():
    node = NS(label=1, coordinates=(2., 3.))
    element = NS(label=1, type="T3D2")
    nodes = NS(nodes=[node])
    elements = NS(elements=[element], name="SAME")
    instance = NS(nodes=[node], elements=[element], nodeSets={"SAME": nodes},
                  elementSets={"SAME": elements}, sectionAssignments=[NS(region=elements, sectionName="bar")])
    field = NS(componentLabels=("S11",), type="TENSOR_3D_FULL", locations=[NS(position="INTEGRATION_POINT")])
    return NS(
        rootAssembly=NS(nodeSets={"SAME": NS(nodes=([node],))}, elementSets={"SAME": NS(elements=([element],))},
                        instances={"A": instance, "B": instance}),
        steps={"Load": NS(frames=[NS(frameValue=0., fieldOutputs={}), NS(frameValue=1., fieldOutputs={"S": field})], historyRegions={})},
        sections={"bar": NS(material="steel", area=10.)}, close=lambda: None)


def test_scoped_regions_preserve_same_names_and_repeated_labels(scanner):
    catalog = scanner.structure_catalog(fake_odb())
    assert len(catalog["regions"]) == 8
    assert len({item["id"] for item in catalog["regions"]}) == 8
    assert sum(item["elementCount"] for item in catalog["regions"]) == 5
    assert catalog["sectionAssignments"] == [
        {"instance": "A", "region": "SAME", "section": "bar"},
        {"instance": "B", "region": "SAME", "section": "bar"}]
    assert catalog["sections"][0]["area"] == 10.


def test_availability_is_per_frame_without_reading_values(scanner):
    catalog = scanner.structure_catalog(fake_odb())
    frames = catalog["steps"][0]["frames"]
    assert frames[0]["fields"] == []
    assert frames[1]["fields"][0]["components"] == ["S11"]
    assert frames[1]["fields"][0]["positions"] == ["INTEGRATION_POINT"]
    assert catalog["fieldAvailability"] == "frame_only_not_region_validated"


def test_scan_read_only_and_catalog_reaches_api(scanner, tmp_path):
    path = tmp_path / "test.odb"
    path.write_bytes(b"fake")
    odb = fake_odb()
    closed = []
    odb.close = lambda: closed.append(True)
    opened = []
    def open_odb(path, **options):
        opened.append(options)
        return odb
    scanner.openOdb = open_odb
    scan = scanner.inspect_odb(str(path))
    assert scan["error"] == ""
    assert opened == [{"readOnly": True}]
    assert closed == [True]
    assert scan["set_details"]["SAME"]["bbox"]["z"] == [0., 0.]
    api = suggested_job_from_scan(scan, {})
    assert api["structureCatalog"] == scan["structure_catalog"]
    assert api["structureCatalog"]["jobStatus"] == "JOB_STATUS_UNKNOWN"
    assert api["analysisWarning"] == ""


@pytest.mark.parametrize("parameters,counts", [(False, False), (True, False), (True, True)])
@pytest.mark.parametrize("status,notice", [
    ("JOB_STATUS_COMPLETED_SUCCESSFULLY", ""),
    ("JOB_STATUS_TERMINATED_BY_EXTERNAL_REQUEST", "外部终止"),
    ("JOB_STATUS_EXITED_WITH_ERROR", "出错退出"),
    ("JOB_STATUS_UNKNOWN", ""),
])
def test_solver_status_is_distinct_from_extraction(scanner, tmp_path, parameters, counts, status, notice):
    path = tmp_path / "partial.odb"
    path.write_bytes(b"data")
    odb = fake_odb()
    odb.diagnosticData = NS(jobStatus=status)
    scanner.openOdb = lambda *args, **kwargs: odb
    scan = scanner.inspect_odb(str(path), parameters_only=parameters, counts_only=counts)
    api = suggested_job_from_scan(scan, {})
    assert api["structureCatalog"]["jobStatus"] == status
    assert not api["error"] and api["steps"] == ["Load"]
    if notice:
        assert notice in api["analysisWarning"] and "仅提取已有帧" in api["analysisWarning"]
    else:
        assert not api["analysisWarning"]


def test_scan_closes_on_metadata_error(scanner, tmp_path):
    odb = fake_odb()
    closed = []
    odb.sections = None
    odb.close = lambda: closed.append(True)
    scanner.openOdb = lambda *args, **kwargs: odb
    scan = scanner.inspect_odb(str(tmp_path / "test.odb"))
    assert scan["error"]
    assert closed == [True]


def test_parameters_keep_real_sets_and_frames_without_visiting_field_data(scanner, tmp_path):
    class Frame:
        def __init__(self, value):
            self.frameValue = value

        @property
        def fieldOutputs(self):
            raise AssertionError("field repository opened")

    path = tmp_path / "model.odb"
    path.write_bytes(b"model")
    odb = fake_odb()
    scanner.openOdb = lambda *args, **kwargs: odb
    full = scanner.inspect_odb(str(path))
    assert not full["error"]
    odb.steps["Load"] = NS(frames=[Frame(0.), Frame(1.)])  # no historyRegions
    del odb.sections
    del odb.rootAssembly.nodeSets["SAME"].nodes[0][0].coordinates
    closed = []
    odb.close = lambda: closed.append(True)
    fast = scanner.inspect_odb(str(path), parameters_only=True)
    assert closed == [True] and not fast["error"]
    assert fast["step_details"] == full["step_details"]
    assert fast["instances"] == full["instances"]
    assert fast["set_details"] == {"SAME": {"node_count": 1, "element_count": 1, "bbox": None}}
    assert suggested_job_from_scan(full, {})["suggested"] == suggested_job_from_scan(fast, {})["suggested"]
    catalog = fast["structure_catalog"]
    assert catalog["scope"] == "parameters" and catalog["fieldAvailability"] == "not_scanned"
    assert catalog["regions"] == full["structure_catalog"]["regions"]
    assert catalog["steps"][0]["frames"] == [{"index": 0, "value": 0.}, {"index": 1, "value": 1.}]


def test_parameters_can_count_frames_without_accessing_them(scanner, tmp_path):
    class CountedFrames:
        def __len__(self):
            return 75000

        def __getitem__(self, index):
            raise AssertionError(f"Unexpected frame access {index}")

    path = tmp_path / "model.odb"
    path.write_bytes(b"model")
    odb = fake_odb()
    odb.steps = {"Empty": NS(frames=[]), "Load": NS(frames=CountedFrames())}
    scanner.openOdb = lambda *args, **kwargs: odb
    result = scanner.inspect_odb(str(path), parameters_only=True, counts_only=True)
    assert not result["error"]
    assert result["step_details"] == [
        {"name": "Empty", "frame_count": 0},
        {"name": "Load", "frame_count": 75000},
    ]
    catalog = result["structure_catalog"]
    assert catalog["frameAvailability"] == "counts_only"
    assert catalog["steps"] == [{"name": "Empty", "frameCount": 0}, {"name": "Load", "frameCount": 75000}]
    with pytest.raises(ValueError, match="parameter scan"):
        scanner.structure_catalog(odb, counts_only=True)


def test_empty_and_streamed_2d_bounds(scanner):
    assert scanner.bounding_box([]) is None
    assert scanner.bounding_box(NS(coordinates=point) for point in [(2, 3), (-1, 8)]) == {
        "x": [-1., 2.], "y": [3., 8.], "z": [0., 0.]}


def test_scan_opens_each_frame_repository_once_and_keeps_step_details(scanner, tmp_path):
    class Frame:
        def __init__(self, time, names):
            self.frameValue = time
            self.names = names
            self.reads = 0

        @property
        def fieldOutputs(self):
            self.reads += 1
            assert self.reads == 1
            return {name: NS(componentLabels=(), type="SCALAR", locations=[]) for name in self.names}

    odb = fake_odb()
    frames = [Frame(0., ("U", "A")), Frame(0.75, ("RF",)), Frame(2., ())]
    odb.steps["Load"].frames = frames
    odb.steps["Load"].historyRegions["contact"] = NS(
        historyOutputs={"CFN3": NS(data=[(0., 0.), (1., 12.)]), "CFS1": NS(data=None)}
    )
    odb.steps["Empty"] = NS(frames=[], historyRegions={})
    path = tmp_path / "sample.odb"
    path.touch()
    scanner.openOdb = lambda *args, **kwargs: odb
    report = scanner.inspect_odb(str(path))
    assert report["error"] == ""
    assert [frame.reads for frame in frames] == [1, 1, 1]
    assert report["field_outputs"] == ["A", "RF", "U"]
    assert report["step_details"] == [
        {"name": "Load", "frame_count": 3, "end_time": 2.},
        {"name": "Empty", "frame_count": 0, "end_time": 0.},
    ]
    catalog = report["structure_catalog"]["steps"]
    assert [[field["name"] for field in frame["fields"]] for frame in catalog[0]["frames"]] == [
        ["A", "U"], ["RF"], []
    ]
    assert report["history_output_details"][0]["regions"][0]["output_previews"] == {
        "CFN3": {"point_count": 2, "first": [0., 0.], "last": [1., 12.]},
        "CFS1": {"point_count": 0, "first": None, "last": None},
    }
    assert report["set_details"]["SAME"] == {
        "node_count": 1, "element_count": 1, "bbox": {"x": [2., 2.], "y": [3., 3.], "z": [0., 0.]}
    }


def test_counts_use_lengths_and_keep_per_instance_element_types(scanner):
    class MeshArray:
        def __init__(self, name, size):
            self.name = name
            self.size = size

        def __len__(self):
            return self.size

        def __getitem__(self, i):
            assert i == 0 and self.size > 0
            return NS(instanceName=self.name)

        def __iter__(self):
            raise AssertionError("unnecessary mesh traversal")

    arrays = (MeshArray("A", 2), MeshArray("B", 1), MeshArray("C", 0), MeshArray("D", 3))
    assert scanner.count_groups(arrays) == 6
    assert scanner.count_groups(arrays[0]) == 2
    instances = {"A": {"T3D2": 20}, "B": {"C3D8R": 3}, "C": {}, "D": {"T3D2": 4}}
    region = NS(elements=arrays, instanceNames=("A", "B", "C", "D"))
    assert scanner._set_element_types(region, "", instances) == {"T3D2": 5, "C3D8R": 1}
    assert scanner._set_element_types(NS(elements=arrays[0]), "A", instances) == {"T3D2": 2}


@pytest.mark.parametrize("names", [None, ("Z",), ("A", "B"), ("A",), ("B",)])
def test_unknown_mismatched_and_mixed_regions_are_counted_from_elements(scanner, names):
    region = NS(instanceNames=names, elements=([
        NS(instanceName="B", label=1, type="C3D8R"),
        NS(instanceName="B", label=2, type="C3D4"),
    ],))
    instances = {"A": {"T3D2": 10}, "B": {"C3D8R": 5, "C3D4": 1}}
    assert scanner._set_element_types(region, "", instances) == {"C3D8R": 1, "C3D4": 1}


def test_single_type_cannot_be_inferred_from_first_element_of_mixed_instance(scanner):
    odb = fake_odb()
    instance = odb.rootAssembly.instances["A"]
    instance.elements.extend([NS(label=2, type="C3D8R"), NS(label=3, type="T3D2")])
    instance.elementSets["SAME"].elements = list(instance.elements[1:])
    catalog = scanner.structure_catalog(odb)
    regions = {(r["scope"], r["instance"], r["kind"]): r for r in catalog["regions"]}
    assert regions["instance", "A", "instance"]["elementTypes"] == {"T3D2": 2, "C3D8R": 1}
    assert regions["instance", "A", "element_set"]["elementTypes"] == {"C3D8R": 1, "T3D2": 1}
    assert regions["assembly", "", "element_set"]["elementTypes"] == {"T3D2": 1}


def test_grouped_nodes_and_empty_subarrays_keep_3d_bounds(scanner):
    groups = ([], [NS(coordinates=(3., 4., -3.))], [NS(coordinates=(-5., 1., 2.))])
    assert scanner.bounding_box(groups) == {"x": [-5., 3.], "y": [1., 4.], "z": [-3., 2.]}
    assert scanner.count_groups(groups) == 2
    assert scanner.count_groups([]) == 0
    assert scanner.bounding_box(([], [])) is None
