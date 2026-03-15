import nox


@nox.session
def mypy(session: nox.Session) -> None:
    session.install("poetry")
    session.run("poetry", "install", external=True)
    session.run("poetry", "run", "mypy", "src", external=True)


@nox.session
def tests(session: nox.Session) -> None:
    session.install("poetry")
    session.run("poetry", "install", external=True)
    session.run(
        "bash",
        "-c",
        'pytest || rc=$?; if [ "$rc" = "5" ]; then echo "No tests collected"; exit 0; else exit "$rc"; fi',
        external=True,
    )



@nox.session
def ruff(session: nox.Session) -> None:
    session.install("poetry")
    session.run("poetry", "install", external=True)
    session.run("poetry", "run", "ruff", "check", ".", external=True)