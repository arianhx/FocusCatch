// Windows Script Host resolves the real desktop even if redirected to OneDrive.
var shell = new ActiveXObject("WScript.Shell");
var file = new ActiveXObject("Scripting.FileSystemObject");
var target = WScript.Arguments.Item(0);
var path = file.BuildPath(shell.SpecialFolders("Desktop"), "FocusCatch.lnk");
var link = shell.CreateShortcut(path);
if (file.FileExists(path) && link.TargetPath.toLowerCase() !== target.toLowerCase()) {
    throw new Error("Another shortcut already uses " + path + ". Rename it first.");
}
link.TargetPath = target;
link.Arguments = "";
link.WorkingDirectory = file.GetParentFolderName(target);
link.IconLocation = target + ",0";
link.Description = "FocusCatch";
link.Save();
if (shell.CreateShortcut(path).TargetPath.toLowerCase() !== target.toLowerCase()) {
    throw new Error("Shortcut verification failed.");
}
WScript.Echo("Verified " + path);

// Retire only our own previous shortcut, keeping it with the old installation.
var oldLink = file.BuildPath(shell.SpecialFolders("Desktop"), "StudyCatch.lnk");
var oldDir = shell.ExpandEnvironmentStrings("%LOCALAPPDATA%\\Programs\\StudyCatch");
var previous = file.BuildPath(oldDir, "StudyCatch.lnk");
if (file.FileExists(oldLink) && file.FolderExists(oldDir) && !file.FileExists(previous)) {
    var old = shell.CreateShortcut(oldLink);
    if (!old.Arguments && old.TargetPath.toLowerCase() === file.BuildPath(oldDir, "StudyCatch.exe").toLowerCase()) {
        file.MoveFile(oldLink, previous);
    }
}
