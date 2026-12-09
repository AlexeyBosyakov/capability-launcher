from app.domain.runs.models import ProcessExit


class TestProcessExitError:
    def test_success(self) -> None:
        assert ProcessExit(exit_code=0).error is None

    def test_non_zero_exit(self) -> None:
        assert ProcessExit(exit_code=1).error == "exited with code 1"

    def test_timeout(self) -> None:
        assert ProcessExit(exit_code=None, timed_out_after=5).error == "timed out after 5s"
