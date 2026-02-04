import configparser
import sys
import traceback
import os
from typing import List

import it.polimi.powmodel_learning.mgrs.Dot2SHA as dot2upp
import it.polimi.powmodel_learning.mgrs.ResMgr as res
import it.polimi.powmodel_learning.mgrs.SHA2Upp as sha2upp
import it.polimi.powmodel_learning.mgrs.VerMgr as ver
from it.polimi.powmodel_learning.mgrs.DistrMgr import get_benchmark_distr, get_benchmark_distr_GR3N
from it.polimi.powmodel_learning.mgrs.ValMgr import get_compatible_traces, get_cut_signals, get_compatible_traces_GR3N, get_cut_signals_GR3N
from it.polimi.powmodel_learning.utils.logger import Logger

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

CASE_STUDY = config['SUL CONFIGURATION']['CASE_STUDY']
SHA_PATH = config['MODEL GENERATION']['SHA_SAVE_PATH']
SHA_NAME = sys.argv[1]

# Create model-specific output directory
PLOT_BASE_PATH = config['RESULTS ANALYSIS']['PLOT_PATH']
model_output_dir = os.path.join(os.path.dirname(PLOT_BASE_PATH.format('')), SHA_NAME)
os.makedirs(model_output_dir, exist_ok=True)

# Initialize logger with model-specific output directory
LOGGER = Logger('main', SHA_NAME, model_output_dir)

LOGGER.info("Starting...")

# Script to VALIDATE a learned SHA:
# 1. L*_SHA output is converted into an Uppaal model
# 2. Available data are analyzed to find traces eligible for validation (i.e., they need to be accepted by the SHA)
# 3. For each eligible trace, energy consumption is estimated and compared against the original data

# Parse .dot file
learned_sha = dot2upp.parse_sha(SHA_PATH.format(SHA_NAME))

for loc in learned_sha.locations:
    out_edges = [edge for edge in learned_sha.edges if edge.start == loc]
    for i, edge in enumerate(out_edges):
        for j, edge_2 in enumerate(out_edges):
            if edge.sync == edge_2.sync and i != j:
                print("duplicate from {} with {}".format(loc.name, edge.sync))

# Route validation based on case study
if CASE_STUDY == "GR3N":
    LOGGER.info("Running GR3N validation...")

    # Get benchmark distribution for GR3N
    benchmark_distr = get_benchmark_distr_GR3N()

    # Find compatible traces for GR3N
    compatible_traces: List[str] = get_compatible_traces_GR3N(learned_sha)

    LOGGER.info("Found {} compatible GR3N traces.".format(len(compatible_traces)))

    for trace in compatible_traces:
        # Extract cut signals for analysis
        sigs = get_cut_signals_GR3N(trace)

        # For GR3N, trace[2] is (tt, start_time, end_time)
        tt = trace[2][0]
        cumulative_time = trace[2][2]

        # PHASE 1: Verify trace compatibility with validation model
        LOGGER.info(f"Phase 1: Verifying trace compatibility for {trace[1]}...")
        sha2upp.generate_upp_model(learned_sha, trace[1], validation=True, tt=tt, TAU=int(cumulative_time) + 100)
        ver.run_exp(SHA_NAME)

        # PHASE 2: Generate full model with real distributions for analysis
        LOGGER.info(f"Phase 2: Generating full model with distributions for {trace[1]}...")
        sha2upp.generate_upp_model(learned_sha, trace[1], validation=False, tt=tt, TAU=int(cumulative_time) + 100)

        # Run SMC simulation (bypasses batch file for proper output capture)
        ver.run_smc_simulation(SHA_NAME)

        # Analyze Results using the full model
        try:
            res.analyze_results_GR3N(sigs, benchmark_distr, plot=True, file_name=trace[1])
        except IndexError:
            traceback.print_exc()
            LOGGER.error("ERROR WITH TRACE {}".format(trace))
        except Exception as e:
            traceback.print_exc()
            LOGGER.error("ERROR ANALYZING TRACE {}: {}".format(trace, e))

else:  # ENERGY case study
    LOGGER.info("Running ENERGY validation...")

    benchmark_distr = get_benchmark_distr()

    # Find compatible traces for ENERGY
    compatible_traces: List[str] = get_compatible_traces(learned_sha)

    LOGGER.info("Found {} compatible traces.".format(len(compatible_traces)))

    for trace in compatible_traces:
        sigs = get_cut_signals(trace)

        # Convert to Uppaal model
        sha2upp.generate_upp_model(learned_sha, trace, tt=trace[2][0], TAU=int((trace[2][2] - trace[2][1]) / 60) - 1)

        # Run Verification
        ver.run_exp(SHA_NAME)

        # Analyze Results
        try:
            res.analyze_results(sigs, benchmark_distr, plot=False, file_name=trace[1])
        except IndexError:
            traceback.print_exc()
            LOGGER.error("ERROR WITH TRACE {}".format(trace))

LOGGER.info("Done.")
