' Runs iai's own start file without a console window. The iai-mcp-daemon task
' runs this through wscript.exe, which has no console of its own. It waits for
' iai and passes on its exit code, so Task Scheduler still sees iai as running
' and still restarts it after a failure.
Option Explicit
Dim shell, target
If WScript.Arguments.Count > 0 Then
    ' "/check" proves that VBScript works on this PC without starting iai.
    If WScript.Arguments(0) = "/check" Then WScript.Quit 17
    WScript.Quit 2
End If
Set shell = CreateObject("WScript.Shell")
target = shell.ExpandEnvironmentStrings("%USERPROFILE%\.iai-mcp\daemon-start.cmd")
WScript.Quit shell.Run("""" & target & """", 0, True)
