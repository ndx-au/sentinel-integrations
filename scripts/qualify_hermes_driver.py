"""Use the real launcher's published command without writing its tree or dependency state."""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path


def main():
    source, launcher = map(lambda p: Path(p).resolve(), sys.argv[1:3])
    scratch = Path(os.environ["TMPDIR"]).resolve()
    assert scratch.is_absolute() and scratch.name.startswith("job.")
    gitdir = source / ".git"
    if gitdir.is_file():
        gitdir = (source / gitdir.read_text().strip().removeprefix("gitdir: ")).resolve()
    if (gitdir / "hermes-update-pull").exists() or (source / ".hermes-update-zip-swap").exists():
        raise RuntimeError("Hermes update recovery is pending; its owner must settle it first")
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE="1", HERMES_DISABLE_LAZY_INSTALLS="1")

    venv_python = launcher.with_name("python")
    direct_venv = venv_python.is_file() and os.access(venv_python, os.X_OK)

    def published(module, args):
        if direct_venv:
            return [str(venv_python), "-B", "-m", module, *args]
        # This launcher's metadata path sets sys.dont_write_bytecode before importing Hermes.
        data = subprocess.check_output(
            [str(launcher), "--print-runtime-command", "--module", module, "--", *args],
            env=env,
            text=True,
        )
        command = json.loads(data)
        assert isinstance(command, list) and Path(command[0]).is_absolute()
        return command

    probe_args = [
        "-n",
        "1",
        "-r",
        "1",
        "-s",
        "import os, runpy",
        'runpy.run_path(os.environ["NDX_HERMES_PROBE"], run_name="__main__")',
    ]
    probe = published("timeit", probe_args)
    if direct_venv:
        subprocess.run(probe, env=dict(env, PYTHONPATH=str(source)), check=True)
        subprocess.run(
            published("hermes_cli.main", ["plugins", "validate", os.environ["NDX_HERMES_PLUGIN"]]),
            env=dict(env, PYTHONPATH=str(source)),
            check=True,
        )
        return
    interpreter = probe[0]
    # Read the owner's selected dependency path using the same Python ABI. This API is read-only.
    read_site = (
        "import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); "
        "from pm.environments import selected_venv, site_packages; "
        "print(site_packages(selected_venv(Path(sys.argv[1]))))"
    )
    owner_env = dict(env, HERMES_HOME=os.environ["NDX_HERMES_OWNER_HOME"])
    owner_env.pop("HERMES_INSTALL_STATE_DIR", None)
    dependency_site = subprocess.check_output(
        [interpreter, "-I", "-B", "-c", read_site, str(source)], env=owner_env, text=True
    ).strip()
    if not Path(dependency_site).is_dir():
        raise RuntimeError("Read-only Hermes dependency environment is unavailable")
    # A private venv carries an immutable reference to the installed packages. Its locks and
    # caches belong to this job; no installation/repair runs against the real Hermes profile.
    private = scratch / "runtime"
    subprocess.run(
        [interpreter, "-I", "-B", "-m", "venv", "--without-pip", str(private)], env=env, check=True
    )
    python = private / "bin/python"
    private_site = subprocess.check_output(
        [str(python), "-I", "-B", "-c", "import site; print(site.getsitepackages()[0])"],
        env=env,
        text=True,
    ).strip()
    (Path(private_site) / "hermes-readonly.pth").write_text(dependency_site + "\n")
    # Provision the plugin's sole mandatory dependency without network or cross-ABI extensions.
    # PyYAML has a supported pure-Python implementation; the checkout environment supplies it.
    import yaml

    shutil.copytree(
        Path(yaml.__file__).parent,
        Path(private_site) / "yaml",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.so", "*.pyd"),
    )

    def run(command):
        # -I ignores PYTHONDONTWRITEBYTECODE; -B is essential for the read-only source guarantee.
        subprocess.run([str(python), "-B", *command[1:]], env=env, check=True)

    run(probe)
    run(published("hermes_cli.main", ["plugins", "validate", os.environ["NDX_HERMES_PLUGIN"]]))


if __name__ == "__main__":
    main()
