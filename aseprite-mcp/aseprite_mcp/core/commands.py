import math
import subprocess
import tempfile
import os
import re
import dotenv

_ENV_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".env"))
dotenv.load_dotenv(dotenv_path=_ENV_PATH)


def lua_escape(s: str) -> str:
    """Escape a string for safe embedding inside a Lua double-quoted string literal."""
    return (
        s.replace("\\", "\\\\")
         .replace('"', '\\"')
         .replace("\n", "\\n")
         .replace("\r", "\\r")
         .replace("\0", "\\0")
    )


def reject_traversal(path: str) -> str | None:
    """Reject parent-directory traversal in a user-supplied path.

    Returns an error message string when the path contains a `..`
    component, or None when the path looks safe.

    The check works on normalized path components, so it does not
    false-positive on filenames like `foo..bar.aseprite` (the previous
    `'..' in path` substring check did). Absolute paths and tilde
    expansion are not rejected here: this function targets traversal
    only, not access scoping.
    """
    parts = os.path.normpath(path).replace("\\", "/").split("/")
    if ".." in parts:
        return "Invalid filename: parent directory traversal not allowed"
    return None


DEFAULT_TIMEOUT_SECONDS = 60.0


def command_timeout() -> float:
    """Seconds an Aseprite run may take, from ASEPRITE_TIMEOUT_SECONDS.

    A missing, non-numeric, non-finite or non-positive value falls back to the
    default.
    """
    try:
        timeout = float(os.getenv("ASEPRITE_TIMEOUT_SECONDS", DEFAULT_TIMEOUT_SECONDS))
    except ValueError:
        return DEFAULT_TIMEOUT_SECONDS
    return timeout if math.isfinite(timeout) and timeout > 0 else DEFAULT_TIMEOUT_SECONDS


class AsepriteCommand:
    """Helper class for running Aseprite commands."""

    @staticmethod
    def _uses_windows_aseprite() -> bool:
        """Whether this WSL process is configured to launch Windows Aseprite."""
        release = ""
        try:
            with open("/proc/sys/kernel/osrelease", encoding="utf-8") as f:
                release = f.read().lower()
        except OSError:
            pass
        executable = os.getenv("ASEPRITE_PATH", "aseprite")
        return "microsoft" in release and "wsl2" in release and executable.lower().endswith(".exe")

    @staticmethod
    def _wslpath(path: str) -> str:
        """Convert a Linux path to the Windows spelling understood by Aseprite."""
        result = subprocess.run(
            ["wslpath", "-w", path], capture_output=True, text=True, check=True,
            stdin=subprocess.DEVNULL,
        )
        return result.stdout.strip()

    @staticmethod
    def _windows_args(args):
        """Convert absolute Linux paths in CLI arguments and Lua string literals."""
        converted = []
        path_options = {"--script", "--save-as", "--sheet", "--data", "--filename"}
        previous = ""
        for arg in args:
            if not isinstance(arg, str):
                converted.append(arg)
            elif arg.startswith("/"):
                converted.append(AsepriteCommand._wslpath(arg))
            elif previous in path_options or os.path.isfile(arg) or arg.lower().endswith(
                (".ase", ".aseprite", ".png", ".gif", ".jpg", ".jpeg", ".bmp", ".lua")
            ):
                converted.append(AsepriteCommand._wslpath(os.path.abspath(arg)))
            else:
                converted.append(arg)
            previous = arg
        return converted

    @staticmethod
    def _windows_lua_paths(script: str) -> str:
        # Paths supplied to Lua APIs (for example Sprite:saveAs) are interpreted
        # by Windows Aseprite, even though the MCP process and temp file are Linux.
        path_literal = re.compile(r'(["\'])(/(?:home|tmp|mnt|var|workspace)/[^"\'\r\n]*)\1')

        def convert(match):
            windows_path = AsepriteCommand._wslpath(match.group(2))
            escaped = windows_path.replace("\\", "\\\\").replace('"', '\\"')
            return f'"{escaped}"'

        return path_literal.sub(convert, script)

    @staticmethod
    def run_command(args):
        """Run an Aseprite command with proper error handling.

        The run is killed after ASEPRITE_TIMEOUT_SECONDS (60 by default), so one
        stuck Aseprite process cannot block the server forever. It never reads
        stdin: the server's own stdin is the MCP stdio pipe.

        Args:
            args: List of command arguments

        Returns:
            tuple: (success, output) where success is a boolean and output is the command output
        """
        timeout = command_timeout()
        try:
            executable = os.getenv('ASEPRITE_PATH', 'aseprite')
            if AsepriteCommand._uses_windows_aseprite():
                args = AsepriteCommand._windows_args(args)
            cmd = [executable] + args
            result = subprocess.run(
                cmd,
                check=True,
                capture_output=True,
                text=True,
                stdin=subprocess.DEVNULL,
                timeout=timeout,
            )
            return True, result.stdout
        except subprocess.CalledProcessError as e:
            return False, e.stderr
        except subprocess.TimeoutExpired:
            return False, (
                f"Aseprite did not finish within {timeout:g}s and was stopped. "
                "Output files may already have been written. "
                "Set ASEPRITE_TIMEOUT_SECONDS to allow longer runs."
            )
    
    @staticmethod
    def execute_lua_script(script_content, filename=None):
        """Execute a Lua script in Aseprite.
        
        Args:
            script_content: Lua script code to execute
            filename: Optional filename to open before executing script
            
        Returns:
            tuple: (success, output)
        """
        # Create a temporary file for the script
        windows_aseprite = AsepriteCommand._uses_windows_aseprite()
        if windows_aseprite:
            script_content = AsepriteCommand._windows_lua_paths(script_content)
        with tempfile.NamedTemporaryFile(suffix='.lua', delete=False, mode='w') as tmp:
            tmp.write(script_content)
            script_path = tmp.name
        
        try:
            args = ["--batch"]
            if filename and os.path.exists(filename):
                args.append(filename)
            args.extend(["--script", script_path])
            
            success, output = AsepriteCommand.run_command(args)
            return success, output
        finally:
            # Clean up the temporary script file
            os.remove(script_path)

    @staticmethod
    def execute_lua_script_checked(script_content, filename=None):
        """Execute a Lua script and surface in-script errors.

        Scripts using this helper signal failure by printing a line
        starting with "ERROR:" (batch-mode scripts cannot affect the
        process exit code from Lua).

        Returns:
            tuple: (success, output) where output is the error message
            when an ERROR: line was printed, or the raw stdout otherwise.
        """
        success, output = AsepriteCommand.execute_lua_script(script_content, filename)
        if not success:
            return False, output
        for line in output.splitlines():
            if line.startswith("ERROR:"):
                return False, line[len("ERROR:"):]
        return True, output
