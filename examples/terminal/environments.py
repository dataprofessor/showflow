from showflow import Recorder

for environment in ("macos", "ubuntu"):
    with Recorder(environment=environment, fps=60) as rec:
        rec.open_terminal()
        greeting = rec.run('echo "Hello world"')
        assert greeting.stdout == "Hello world"
        rec.run("python --version")
        result = rec.run('python -c "print(sum(range(1, 11)))"')
        assert result.stdout == "55"
    rec.export(f"{environment}.mp4")
