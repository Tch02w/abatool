import json
import tempfile
import unittest
from contextlib import chdir
from pathlib import Path

from modules.submitter.app_settings import (
    load_app_settings,
    load_settings_section,
    save_app_settings,
    save_settings_section,
)
from modules.submitter.command import (
    build_abaqus_command,
    queue_item_to_options,
)
from modules.submitter.job_draft import LocalJobDraft
from modules.submitter.local_job_execution import _execution_command
from modules.submitter.local_workspace import plan_workspace
from modules.submitter.models import QueueItem
from modules.submitter.scheduler_adapter import queue_item_to_job_specification


class LocalJobDraftTests(unittest.TestCase):
    def test_relative_inputs_keep_their_meaning_after_reopening_elsewhere(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            for directory in ("launch", "restart", "ssd", "archive"):
                (root / directory).mkdir()
            with chdir(root):
                for name in ("next.inp", "restart/old.odb", "umat.for"):
                    Path(name).touch()
                draft = LocalJobDraft(
                    inp_file="next.inp", oldjob_path="restart/old.odb", fortran_path="umat.for",
                    use_ssd_calculation=True, calculation_root_dir="ssd", archive_dir="archive",
                )
                preview = draft.preview()
                item = QueueItem(inp_path="next.inp")
                draft.apply_to_queue_item(item)
            with chdir(root / "launch"):
                plan = plan_workspace(item)
                command = _execution_command(item, plan.prepared_inp, plan.oldjob_arg, validation_inp=plan.source_inp)
                self.assertEqual(command, preview["command"])
                self.assertEqual(str(plan.work_dir), preview["workDirectory"])
                self.assertEqual(str(Path(item.archive_dir) / item.job_name), preview["archivePath"])

    def test_preview_matches_local_launch_before_any_files_are_staged(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir).resolve()
            source = root / "source files" / "source input.inp"
            parent = root / "restart files" / "parent.odb"
            fortran = root / "material input=steel.for"
            scratch = root / "ssd"
            archive = root / "archive"
            for path in (source.parent, parent.parent, scratch, archive):
                path.mkdir()
            for path in (source, parent, fortran):
                path.touch()

            for staged in (False, True):
                for check_only in (False, True):
                    with self.subTest(staged=staged, check_only=check_only):
                        draft = LocalJobDraft(
                            inp_file=str(source), job_name="GJA-8+2",
                            oldjob_path=str(parent), fortran_path=str(fortran), datacheck=check_only,
                            use_ssd_calculation=staged, calculation_root_dir=str(scratch), archive_dir=str(archive),
                        )
                        preview = draft.preview()
                        self.assertTrue(preview["valid"], preview["validationMessage"])
                        item = QueueItem(inp_path=str(source))
                        draft.apply_to_queue_item(item)
                        plan = plan_workspace(item)
                        launch = _execution_command(item, plan.prepared_inp, plan.oldjob_arg, validation_inp=source)
                        self.assertEqual(preview["command"], launch)
                        self.assertEqual(preview["workDirectory"], str(plan.work_dir))
                        self.assertEqual(plan.work_dir, scratch / item.job_name if staged else source.parent)
                        self.assertEqual(preview["archivePath"], str(archive / item.job_name))
                        self.assertIn('input="source input.inp"', launch)
                        self.assertIn("oldjob=parent" if staged else f'oldjob="{parent.with_suffix("")}"', launch)
                        self.assertFalse((scratch / item.job_name).exists())
                        self.assertFalse((archive / item.job_name).exists())

    def test_pending_restart_is_previewable_but_missing_subroutine_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            root = Path(temporary_dir)
            source = root / "next.inp"
            source.touch()
            fields = {
                "inp_file": str(source),
                "oldjob_path": str(root / "pending.odb"),
                "calculation_root_dir": str(root / "disabled"),
            }
            draft = LocalJobDraft(**fields)
            self.assertTrue(draft.preview()["valid"])
            item = QueueItem(inp_path=str(source))
            draft.apply_to_queue_item(item)
            self.assertEqual(item.calculation_root_dir, "")
            with self.assertRaisesRegex(FileNotFoundError, "Restart"):
                plan_workspace(item)
            invalid = LocalJobDraft(**fields, fortran_path=str(root / "missing.for")).preview()
            self.assertFalse(invalid["valid"])
            self.assertIn("Fortran", invalid["validationMessage"])
            self.assertEqual(invalid["command"], "")

    def test_visible_submission_values_build_the_exact_local_command(self) -> None:
        draft = LocalJobDraft(
            inp_file=r"C:\Models\phase2.inp",
            job_name="custom_phase2",
            cpus=0,
            memory_value="80",
            memory_unit="%",
            oldjob_path=r"C:\Models\phase1.odb",
            fortran_path=r"C:\Models\umat.for",
            interactive=True,
            datacheck=True,
            abaqus_command=r"C:\Program Files\SIMULIA\abaqus.bat",
        )

        command = build_abaqus_command(draft.to_submit_options())

        self.assertEqual(
            command,
            '"C:\\Program Files\\SIMULIA\\abaqus.bat" '
            "job=custom_phase2 input=phase2.inp oldjob=phase1 "
            'user="C:\\Models\\umat.for" memory=80% datacheck interactive',
        )

    def test_draft_values_reach_queue_and_scheduler(self) -> None:
        draft = LocalJobDraft(
            inp_file=r"D:\Jobs\phase2.inp",
            job_name="final_phase",
            cpus=12,
            memory_value="24",
            memory_unit="GB",
            abaqus_command="abq2024.bat",
            priority=10,
            use_ssd_calculation=True,
            calculation_root_dir=r"D:\Abaqus_Cal",
            archive_dir=r"E:\Results",
        )
        item = QueueItem(inp_path=draft.inp_file)

        draft.apply_to_queue_item(item)
        specification = queue_item_to_job_specification(
            item,
            queue_items=[item],
            submitted_order=0,
        )
        restored_options = queue_item_to_options(item, default_cpus=4)

        self.assertEqual(item.job_name, "final_phase")
        self.assertEqual(item.memory, "24gb")
        self.assertEqual(item.abaqus_command, "abq2024.bat")
        self.assertEqual(specification.resources.cores, 12)
        self.assertEqual(specification.priority, 10)
        self.assertEqual(restored_options.abaqus_command, "abq2024.bat")
        self.assertTrue(item.archive_after_complete)
        self.assertTrue(item.cleanup_after_archive)

    def test_local_workspace_paths_are_validated_before_submission(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            valid_draft = LocalJobDraft(
                use_ssd_calculation=True,
                calculation_root_dir=temporary_dir,
                archive_dir=temporary_dir,
            )
            invalid_draft = LocalJobDraft(
                use_ssd_calculation=True,
                calculation_root_dir=str(Path(temporary_dir) / "missing"),
            )

            self.assertEqual(valid_draft.validate_local_paths(), (True, ""))
            ok, message = invalid_draft.validate_local_paths()
            self.assertFalse(ok)
            self.assertIn("SSD 工作目录不存在", message)


class AppSettingsTests(unittest.TestCase):
    def test_section_save_preserves_legacy_and_unrelated_values(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_dir:
            path = Path(temporary_dir) / "settings.json"
            save_app_settings(
                {
                    "qt_ssd_work_dir": r"D:\OldCal",
                    "unrelated": {"keep": True},
                },
                path=path,
            )

            save_settings_section(
                "workbench",
                {
                    "job_name": "phase2",
                    "calculation_root_dir": r"D:\NewCal",
                },
                path=path,
            )

            payload = load_app_settings(path)
            self.assertEqual(payload["qt_ssd_work_dir"], r"D:\OldCal")
            self.assertEqual(payload["unrelated"], {"keep": True})
            self.assertEqual(
                load_settings_section("workbench", path=path),
                {
                    "job_name": "phase2",
                    "calculation_root_dir": r"D:\NewCal",
                },
            )
            with path.open("r", encoding="utf-8") as stream:
                self.assertEqual(json.load(stream), payload)


if __name__ == "__main__":
    unittest.main()
