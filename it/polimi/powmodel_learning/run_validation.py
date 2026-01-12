#!/usr/bin/env python
"""
Standalone validation runner for GR3N_SIM
This script sets up all necessary paths and imports to run validation.
"""

import sys
import os

# Add the project root to Python path
# This script is in it/polimi/powmodel_learning/, so go up 3 levels to get to project root
script_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(os.path.dirname(script_dir)))
sys.path.insert(0, project_root)

# Change to project root directory (important for config.ini path)
os.chdir(project_root)

# Set the SHA_NAME as a command line argument replacement
if len(sys.argv) < 2:
    sys.argv.append('GR3N_SIM')
if len(sys.argv) < 3:
    sys.argv.append('dummy_arg')

print(f"[run_validation] Starting validation for {sys.argv[1]}")
print(f"[run_validation] Working directory: {os.getcwd()}")
print(f"[run_validation] Project root: {project_root}")
print(f"[run_validation] Python path: {sys.path[:3]}")

# Now import and run the validation module
try:
    import it.polimi.powmodel_learning.validation as validation_module
    print("[run_validation] Validation module loaded successfully")
    print("[run_validation] Validation script is executing...")
except Exception as e:
    print(f"[run_validation] ERROR: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
