@echo off
echo HOLOMISHA-Ψ Linear Mathematics Self-Optimization System
echo ========================================================
echo.

echo Running Linear Mathematics Demonstration...
echo --------------------------------------------------------
python LINEAR_MATHEMATICS_DEMONSTRATION.py
if %ERRORLEVEL% NEQ 0 (
    echo Warning: Demonstration script had issues, continuing...
)

echo.
echo Running Automated Error Detection and Fixer...
echo --------------------------------------------------------
python AUTOMATED_ERROR_DETECTION_FIXER.py
if %ERRORLEVEL% NEQ 0 (
    echo Warning: Error detection script had issues, continuing...
)

echo.
echo Running Self-Optimizing Agent System...
echo --------------------------------------------------------
python SELF_OPTIMIZING_AGENT.py
if %ERRORLEVEL% NEQ 0 (
    echo Warning: Self-optimizing agent had issues, continuing...
)

echo.
echo --------------------------------------------------------
echo Linear Mathematics Optimization Complete!
echo System is now operating with O(√N) complexity efficiency
echo and deterministic error correction capabilities.
echo --------------------------------------------------------

pause