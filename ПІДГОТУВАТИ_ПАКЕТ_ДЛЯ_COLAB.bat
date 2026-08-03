        @echo off
        chcp 65001 >nul
        title A.B.S.O.L.U.T.E. - пiдготовка пакета для Google Colab
            echo ============================================================
echo   Готую пакет для Google Colab... зачекай ~10 секунд
echo ============================================================

set "SRC=D:\A.B.S.O.L.U.T.E"
set "DST=D:\A.B.S.O.L.U.T.E\ABSOLUTE_COLAB"

rem -- чиста збірка --
if exist "%DST%" rmdir /S /Q "%DST%"
mkdir "%DST%\core"
mkdir "%DST%\tests"
mkdir "%DST%\benchmarks"

rem -- 7 файлiв ядра --
copy /Y "%SRC%\core\grover_attention.py"      "%DST%\core\" >nul
copy /Y "%SRC%\core\maekawa_quorum.py"        "%DST%\core\" >nul
copy /Y "%SRC%\core\fdc_scheduler.py"         "%DST%\core\" >nul
copy /Y "%SRC%\core\amt_trainer.py"           "%DST%\core\" >nul
copy /Y "%SRC%\core\amt_aqua_trainer.py"      "%DST%\core\" >nul
copy /Y "%SRC%\core\aqua_lm_trainer.py"       "%DST%\core\" >nul
copy /Y "%SRC%\core\paged_grover_cache.py"    "%DST%\core\" >nul

rem -- бенчмарк --
copy /Y "%SRC%\benchmarks\tox21_aqua_benchmark.py" "%DST%\benchmarks\" >nul

rem -- 3 файли тестiв --
copy /Y "%SRC%\tests\unit\test_amt_maekawa.py"          "%DST%\tests\" >nul
copy /Y "%SRC%\tests\unit\test_amt_aqua_integration.py" "%DST%\tests\" >nul
copy /Y "%SRC%\tests\unit\test_tox21_benchmark.py"      "%DST%\tests\" >nul

rem -- перевiрка, що всi 11 файлiв на мiсцi --
set COUNT=0
for /R "%DST%" %%F in (*.py) do set /A COUNT+=1
echo Скопiйовано файлiв: %COUNT% (має бути 11)
if not "%COUNT%"=="11" (
    echo УВАГА: файлiв менше 11! Скопiюй це вiкно i покажи асистенту.
    pause
    exit /b 1
)

rem -- zip через вбудований PowerShell --
if exist "%SRC%\ABSOLUTE_COLAB.zip" del /Q "%SRC%\ABSOLUTE_COLAB.zip"
powershell -NoProfile -Command "Compress-Archive -Path '%DST%' -DestinationPath '%SRC%\ABSOLUTE_COLAB.zip' -Force"

if exist "%SRC%\ABSOLUTE_COLAB.zip" (
    echo.
    echo ============================================================
    echo   ГОТОВО!
    echo   Файл: D:\A.B.S.O.L.U.T.E\ABSOLUTE_COLAB.zip
    echo   Наступний крок: вiдкрий colab.research.google.com
    echo   i завантаж туди блокнот COLAB_БЛОКНОТ_ГОТОВИЙ.ipynb
    echo   (вiн лежить поруч, у D:\A.B.S.O.L.U.T.E)
    echo ============================================================
) else (
    echo ПОМИЛКА: zip не створився. Скопiюй це вiкно i покажи асистенту.
)
echo.
pause
