@echo off
REM robot.cmd -- wrapper Windows para lib\robot.jar
REM Uso: scripts\robot.cmd <subcommand> [args...]
REM Ex.:  scripts\robot.cmd --version
REM       scripts\robot.cmd reason --reasoner ELK --input data\doid.owl ...

setlocal
set REPO_ROOT=%~dp0..
set ROBOT_JAR=%REPO_ROOT%\lib\robot.jar

if not exist "%ROBOT_JAR%" (
    echo [FAIL] %ROBOT_JAR% not found. Run: bash scripts/setup_robot.sh 1>&2
    exit /b 1
)

REM -Xmx4G ajuda em merges DOID+HPO+bridge grandes.
java -Xmx4G -jar "%ROBOT_JAR%" %*
