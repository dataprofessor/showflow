from showflow import Recorder

with Recorder(fps=60) as rec:
    rec.open_terminal(shell="zsh")
    rec.run('echo "Hello world"')
    rec.run("python --version")
    rec.run('python -c "print(sum(range(1, 11)))"')

rec.export("terminal.mp4")
