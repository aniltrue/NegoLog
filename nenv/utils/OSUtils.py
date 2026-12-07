import os
import shutil
import subprocess
import platform


def open_folder(directory: str):
    """
    This method shows the directory in the operating system's file manager.

    :param directory: The directory to open
    :raises OSError: If no file manager can be launched (e.g., a headless Linux server without ``xdg-open``)
    """
    # Get the absolute path
    path = os.path.realpath(os.path.join(os.getcwd(), directory))
    system = platform.system()

    if system == "Windows":
        os.startfile(path)
        return

    opener = {"Darwin": "open", "Linux": "xdg-open"}.get(system)

    if opener is None:
        raise OSError(f"Unsupported operating system: {system}")

    if shutil.which(opener) is None:
        raise OSError(f"Cannot open the folder because '{opener}' is not available (no desktop environment?). "
                      f"The folder is located at: {path}")

    subprocess.call([opener, path])
