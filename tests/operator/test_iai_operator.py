"""iai wake and iai Brain startup in the operator launcher.

The behaviour tests run Iai-Operator.ps1 under Windows PowerShell 5.1, which the
desktop shortcuts use. They need Windows and skip elsewhere.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OPERATOR = ROOT / "scripts" / "operator"
HELPER = OPERATOR / "Iai-Operator.ps1"
POWERSHELL = Path(os.environ.get("SystemRoot", r"C:\Windows")) / "System32/WindowsPowerShell/v1.0/powershell.exe"


def run_ps(script: str, env: dict[str, str] | None = None, timeout: int = 90) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "case.ps1"
        path.write_text(textwrap.dedent(script), encoding="ascii")
        return subprocess.run(
            [str(POWERSHELL), "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(path)],
            capture_output=True, text=True, timeout=timeout, env={**os.environ, **(env or {})},
        )


class LauncherContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        read = lambda name: (OPERATOR / name).read_text(encoding="utf-8")  # noqa: E731
        cls.start, cls.stop = read("Start-Orion.ps1"), read("Stop-Orion.ps1")
        cls.installer, cls.helper = read("Install-Orion-Desktop-Shortcuts.ps1"), read("Iai-Operator.ps1")

    def test_iai_wakes_before_hermes_and_brain_starts_after_the_hud(self):
        order = [self.start.index(token) for token in (
            "$notesOk = Invoke-OrionNotesImport", "$iaiReady = Start-OrionIai", 'Get-Command "hermes"', "$hud = Start-OrionHudBridge",
            "$brain = Start-OrionBrain", 'Write-Host "ORION READY"')]
        self.assertEqual(order, sorted(order))

    def test_stop_closes_owned_brain_before_dropping_state_and_leaves_iai_alone(self):
        self.assertLess(self.stop.index("Stop-OrionOwnedBrain -SessionState $sessionState"),
                        self.stop.rindex("Remove-Item -LiteralPath $statePath -Force"))
        for token in ("Start-OrionIai", "daemon stop", "Request-OrionIaiWake"):
            self.assertNotIn(token, self.stop)

    def test_installer_ships_the_helper(self):
        self.assertIn("$sourceIaiHelper,", self.installer)
        self.assertIn("Copy-Item -LiteralPath $sourceIaiHelper -Destination $InstallDirectory", self.installer)
        self.assertIn('Copy-Item -Path (Join-Path $sourceNotesImport "*.py")', self.installer)
        self.assertIn("Copy-Item -LiteralPath $sourceIaiWindow, $sourceIaiHidden", self.installer)
        self.assertNotIn("Set-OrionIaiWindow -", self.installer + self.start)

    def test_the_notes_import_never_stops_iai(self):
        self.assertNotIn("daemon stop", self.start + self.helper)

    def test_operator_scripts_are_ascii(self):
        # Windows PowerShell 5.1 misreads UTF-8 without a BOM.
        for path in [*OPERATOR.glob("*.ps1"), *OPERATOR.glob("*.vbs")]:
            with self.subTest(script=path.name):
                path.read_bytes().decode("ascii")


@unittest.skipUnless(os.name == "nt", "needs Windows PowerShell")
class WindowsBehaviourTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.base = Path(self.tmp.name).resolve()
        (self.base / "logs").mkdir()
        (self.base / "store").mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def prelude(self) -> str:
        return (f". '{OPERATOR / 'Hud-Operator.ps1'}'\n. '{HELPER}'\n"
                f"$script:IaiStoreRoot = '{self.base / 'store'}'\n")

    def ps(self, body: str, env=None) -> str:
        result = run_ps(self.prelude() + textwrap.dedent(body), env)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_every_operator_script_parses(self):
        for path in sorted(OPERATOR.glob("*.ps1")):
            with self.subTest(script=path.name):
                result = run_ps(f"""
                    $errors = $null
                    [void][System.Management.Automation.Language.Parser]::ParseFile('{path}', [ref]$null, [ref]$errors)
                    $errors | ForEach-Object {{ Write-Host $_ }}
                    exit $errors.Count
                """)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    # iai wake ----------------------------------------------------------------

    IAI = """
        $script:starts = 0
        $script:taskState = '{state}'
        function Test-OrionIaiReady {{ return $script:starts -ge {needed} }}
        function Get-OrionIaiTask {{ return [PSCustomObject]@{{ State = $script:taskState }} }}
        function Request-OrionIaiWake {{ {request}; $script:starts++ }}
        $ok = Start-OrionIai -TimeoutSeconds 3
        Write-Host "RESULT=$ok STARTS=$($script:starts)"
    """

    def test_wake_cases(self):
        cases = {
            "awake already": (dict(state="Running", needed=0, request=""), "RESULT=True STARTS=0"),
            "asleep": (dict(state="Ready", needed=1, request=""), "RESULT=True STARTS=1"),
            "busy is left alone": (dict(state="Running", needed=1, request=""), "RESULT=False STARTS=0"),
            "asked only once": (dict(state="Ready", needed=9, request=""), "RESULT=False STARTS=1"),
            "refused start is not fatal": (dict(state="Ready", needed=1, request="throw 'refused'"), "RESULT=False STARTS=0"),
        }
        for name, (values, expected) in cases.items():
            with self.subTest(case=name):
                self.assertIn(expected, self.ps(self.IAI.format(**values)))

    def test_ready_needs_an_up_answer_and_both_ipc_files(self):
        out = self.ps("""
            $script:text = "iai status`n  daemon         UP`n  records        5"
            function Get-OrionIaiStatusText { return $script:text }
            Write-Host "NOFILES=$(Test-OrionIaiReady)"
            foreach ($n in '.daemon.port','.daemon.token') { Set-Content (Join-Path $script:IaiStoreRoot $n) 'x' }
            Write-Host "UP=$(Test-OrionIaiReady)"
            $script:text = "iai status`n  daemon         DOWN"
            Write-Host "DOWN=$(Test-OrionIaiReady)"
        """)
        for expected in ("NOFILES=False", "UP=True", "DOWN=False"):
            self.assertIn(expected, out)

    def test_signal_is_written_before_a_start_that_fails(self):
        fake = self.base / "scripts"
        fake.mkdir()
        out = self.ps(f"""
            $script:IaiScriptsRoot = '{fake}'
            # findstr treats "start" as a missing file here, so it always fails.
            Copy-Item "$env:SystemRoot\\System32\\findstr.exe" '{fake / 'iai-mcp.exe'}'
            try {{ Request-OrionIaiWake }} catch {{ Write-Host "START=$($_.Exception.Message)" }}
            $signal = Get-Content (Join-Path $script:IaiStoreRoot 'wake.signal') -Raw | ConvertFrom-Json
            Write-Host "SOURCE=$($signal.source)"
            Write-Host "TMP=$(@(Get-ChildItem $script:IaiStoreRoot -Filter '*.tmp').Count)"
        """)
        self.assertIn("START=iai refused to start", out)
        self.assertIn("SOURCE=start-orion", out)
        self.assertIn("TMP=0", out)

    # iai window --------------------------------------------------------------

    def fake_iai(self, body: str) -> dict[str, str]:
        store = self.base / "home dir" / ".iai-mcp"
        store.mkdir(parents=True)
        (store / "daemon-start.cmd").write_text("@echo off\r\n" + body, encoding="ascii")
        return {**os.environ, "USERPROFILE": str(store.parent)}

    def test_hidden_launcher_waits_passes_the_exit_code_and_shows_no_window(self):
        probe = self.base / "probe.py"
        seen = self.base / "seen.txt"
        probe.write_text(
            "import ctypes, sys, time\n"
            "k, u = ctypes.windll.kernel32, ctypes.windll.user32\n"
            "k.GetConsoleWindow.restype = ctypes.c_void_p\n"
            "u.IsWindowVisible.argtypes = [ctypes.c_void_p]\n"
            "time.sleep(2)\n"
            f"open(r'{seen}', 'w').write(str(bool(u.IsWindowVisible(k.GetConsoleWindow()))))\n")
        env = self.fake_iai(f'"{sys.executable}" "{probe}"\r\nexit /b 5\r\n')
        wscript = Path(os.environ["SystemRoot"]) / "System32/wscript.exe"
        run = lambda *a: subprocess.run(  # noqa: E731
            [str(wscript), "//B", "//Nologo", str(OPERATOR / "iai-hidden.vbs"), *a], env=env, timeout=60).returncode
        self.assertEqual(run("/check"), 17)
        self.assertFalse(seen.exists())
        self.assertEqual(run(), 5)
        self.assertEqual(seen.read_text(), "False")

    def test_real_task_changes_only_its_action_and_undo_restores_it(self):
        self.fake_iai("exit /b 0\r\n")
        store = self.base / "home dir" / ".iai-mcp"
        out = self.ps(f"""
            $script:IaiStoreRoot = '{store}'
            $script:IaiTaskName = 'orion-test-iai-window-' + [guid]::NewGuid().ToString('N')
            $action = New-ScheduledTaskAction -Execute (Join-Path $script:IaiStoreRoot 'daemon-start.cmd') -WorkingDirectory $script:IaiStoreRoot
            $trigger = New-ScheduledTaskTrigger -AtLogOn
            $trigger.Enabled = $false
            $settings = New-ScheduledTaskSettingsSet -Hidden -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit 0
            $null = Register-ScheduledTask -TaskName $script:IaiTaskName -Action $action -Trigger $trigger -Settings $settings
            try {{
                $before = Export-ScheduledTask -TaskName $script:IaiTaskName
                Set-OrionIaiWindow -Hidden $true
                Write-Host "MODE=$(Get-OrionIaiWindowMode -Action (Get-OrionIaiTask).Actions[0])"
                $hidden = Export-ScheduledTask -TaskName $script:IaiTaskName
                $strip = '(?s)<Command>.*?</Command>|\s*<Arguments>.*?</Arguments>'
                Write-Host "ONLYACTION=$(($before -replace $strip) -eq ($hidden -replace $strip))"
                Set-OrionIaiWindow -Hidden $true
                Set-OrionIaiWindow -Hidden $false
                Write-Host "UNDONE=$((Export-ScheduledTask -TaskName $script:IaiTaskName) -eq $before)"
                $script:IaiHiddenLauncher = 'C:\missing\iai-hidden.vbs'
                try {{ Set-OrionIaiWindow -Hidden $true }} catch {{ Write-Host "REFUSED=$($_.Exception.Message)" }}
                Write-Host "INTACT=$((Export-ScheduledTask -TaskName $script:IaiTaskName) -eq $before)"
                $null = Set-ScheduledTask -TaskName $script:IaiTaskName -Action (New-ScheduledTaskAction -Execute 'other.exe')
                try {{ Set-OrionIaiWindow -Hidden $true }} catch {{ Write-Host "FOREIGN=$($_.Exception.Message)" }}
            }}
            finally {{ Unregister-ScheduledTask -TaskName $script:IaiTaskName -Confirm:$false }}
        """)
        for expected in ("MODE=hidden", "ONLYACTION=True", "already hidden", "UNDONE=True",
                         "REFUSED=the hidden launcher does not run", "INTACT=True", "FOREIGN=the orion-test"):
            self.assertIn(expected, out)

    def test_changing_the_task_leaves_a_running_iai_alone(self):
        marker = self.base / "finished.txt"
        self.fake_iai(f'ping -n 9 127.0.0.1 >nul\r\necho done> "{marker}"\r\n')
        out = self.ps(f"""
            $script:IaiStoreRoot = '{self.base / 'home dir' / '.iai-mcp'}'
            $script:IaiTaskName = 'orion-test-iai-window-' + [guid]::NewGuid().ToString('N')
            $me = [Security.Principal.WindowsIdentity]::GetCurrent().Name
            $null = Register-ScheduledTask -TaskName $script:IaiTaskName -Principal (New-ScheduledTaskPrincipal -UserId $me -LogonType S4U) `
                -Action (New-ScheduledTaskAction -Execute (Join-Path $script:IaiStoreRoot 'daemon-start.cmd'))
            try {{
                Start-ScheduledTask -TaskName $script:IaiTaskName
                Start-Sleep -Seconds 3
                Write-Host "BEFORE=$((Get-ScheduledTask -TaskName $script:IaiTaskName).State)"
                Set-OrionIaiWindow -Hidden $true
                Write-Host "AFTER=$((Get-ScheduledTask -TaskName $script:IaiTaskName).State)"
                Start-Sleep -Seconds 10
                Write-Host "FINISHED=$(Test-Path -LiteralPath '{marker}')"
            }}
            finally {{ Unregister-ScheduledTask -TaskName $script:IaiTaskName -Confirm:$false }}
        """)
        for expected in ("BEFORE=Running", "AFTER=Running", "FINISHED=True"):
            self.assertIn(expected, out)

    # notes import ------------------------------------------------------------

    def notes(self, reply: str, running="$false", state="Ready", ready="$false") -> str:
        script = self.base / "fake_import.py"
        script.write_text(f"import sys\nprint('noise', file=sys.stderr)\n{reply}\nsys.exit(1)\n")
        return self.ps(f"""
            $script:OrionNotesImport = '{script}'
            function Get-OrionIaiTask {{ return [PSCustomObject]@{{ State = '{state}' }} }}
            function Test-OrionIaiReady {{ return {ready} }}
            $ok = Invoke-OrionNotesImport -LogRoot '{self.base / 'logs'}' -CompanionRunning {running} -PythonPath '{sys.executable}'
            Write-Host "RESULT=$ok"
        """)

    def test_notes_import_results(self):
        line = ("print('{{\"status\": \"{}\", \"new\": 2, \"changed\": 1, \"removed\": 0, "
                "\"seconds\": 7, \"error\": \"sample_error\"}}')")
        for status, message, ok in (("current", "already up to date", True),
                                    ("imported", "done in 7 seconds (2 new, 1 edited, 0 removed)", True),
                                    ("busy", "tried again at the next start", True),
                                    ("review", "--allow-large", False), ("error", "FAILED - sample_error", False)):
            with self.subTest(status=status):
                out = self.notes(line.format(status))
                self.assertIn(message, out)
                self.assertIn(f"RESULT={ok}", out)
        for broken in ("", "print('not json')"):
            with self.subTest(reply=broken):
                out = self.notes(broken)
                self.assertIn("FAILED", out)
                self.assertIn("RESULT=False", out)

    def test_notes_import_waits_while_orion_or_iai_is_running(self):
        for case in (dict(running="$true"), dict(state="Running"), dict(ready="$true")):
            with self.subTest(case=case):
                out = self.notes("raise SystemExit('must not run')", **case)
                self.assertIn("skipped", out)
                self.assertIn("RESULT=True", out)
                self.assertNotIn("checking", out)

    # iai Brain ---------------------------------------------------------------

    def fake_brain(self) -> tuple[Path, dict[str, str], int]:
        package = self.base / "pkg" / "iai_mcp"
        package.mkdir(parents=True)
        (package / "__init__.py").write_text("")
        (package / "iai_cli.py").write_text(textwrap.dedent('''
            import sys
            from http.server import BaseHTTPRequestHandler, HTTPServer
            class H(BaseHTTPRequestHandler):
                def do_GET(self):
                    body = "<title>IAI \\u2014 cybernetic brain</title>".encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "text/html; charset=utf-8")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)
                def log_message(self, *a): pass
            HTTPServer(("127.0.0.1", int(sys.argv[sys.argv.index("--port") + 1])), H).serve_forever()
        '''))
        # A real venv, so its python.exe starts the interpreter as a child.
        venv = self.base / "venv"
        subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            port = s.getsockname()[1]
        return venv / "Scripts" / "python.exe", {"PYTHONPATH": str(self.base / "pkg")}, port

    def test_brain_start_reuse_and_stop(self):
        python, env, port = self.fake_brain()
        out = self.ps(f"""
            $script:OrionBrainPort = {port}
            $first = Start-OrionBrain -LogRoot '{self.base / 'logs'}' -PythonPath '{python}'
            $serving = Get-OrionBrainListenerPid
            Write-Host "OWNED=$($first.brainStartedByOrion) SERVING=$($first.brainPid -eq $serving)"
            # Round-trip through JSON, as launcher-session.json does.
            $state = [PSCustomObject]$first | ConvertTo-Json | ConvertFrom-Json
            $again = Start-OrionBrain -LogRoot '{self.base / 'logs'}' -PriorState $state -PythonPath '{python}'
            Write-Host "REUSED=$($again.brainStartedByOrion -and $again.brainPid -eq $first.brainPid)"
            $stranger = Start-OrionBrain -LogRoot '{self.base / 'logs'}' -PythonPath '{python}'
            Write-Host "UNCLAIMED=$(!$stranger.brainStartedByOrion)"
            Stop-OrionOwnedBrain -SessionState ([PSCustomObject]$stranger)
            Write-Host "STILLUP=$(Test-OrionBrainEndpoint)"
            Stop-OrionOwnedBrain -SessionState $state
            Start-Sleep -Milliseconds 500
            Write-Host "DOWN=$(!(Test-OrionBrainEndpoint))"
            Stop-OrionOwnedBrain -SessionState $state
        """, env)
        for expected in ("OWNED=True SERVING=True", "REUSED=True", "UNCLAIMED=True",
                         "STILLUP=True", "DOWN=True", "gone or no longer matches"):
            self.assertIn(expected, out)

    def test_brain_never_takes_over_a_port_used_by_something_else(self):
        with socket.socket() as busy:
            busy.bind(("127.0.0.1", 0))
            busy.listen()
            out = self.ps(f"""
                $script:OrionBrainPort = {busy.getsockname()[1]}
                try {{ $null = Start-OrionBrain -LogRoot '{self.base / 'logs'}' }}
                catch {{ Write-Host "REFUSED=$($_.Exception.Message)" }}
            """)
        self.assertIn("which is not a responding iai Brain", out)

    def test_brain_that_exits_at_once_is_reported(self):
        out = self.ps(f"""
            $script:OrionBrainPort = 1
            function Test-OrionBrainEndpoint {{ return $false }}
            function Get-OrionBrainListenerPid {{ return $null }}
            try {{ $null = Start-OrionBrain -LogRoot '{self.base / 'logs'}' -PythonPath '{sys.executable}' }}
            catch {{ Write-Host "FAILED=$($_.Exception.Message)" }}
        """)
        self.assertIn("iai Brain exited during startup", out)


if __name__ == "__main__":
    unittest.main(verbosity=2)
