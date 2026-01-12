import configparser
from typing import List

import it.polimi.powmodel_learning.mgrs.Upp2Sig as upp2sig
import it.polimi.powmodel_learning.viz.plotter as pltr
from it.polimi.powmodel_learning.mgrs.DistrMgr import KDE_Distr
from it.polimi.powmodel_learning.model.sigfeatures import SampledSignal, SignalPoint, Timestamp
from it.polimi.powmodel_learning.utils.logger import Logger

LOGGER = Logger('Results Manager')

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

CS_VERSION = config['SUL CONFIGURATION']['CS_VERSION']
N = int(config['MODEL VERIFICATION']['N'])


def fix_sigs(sigs: List[SampledSignal]):
    for sig in sigs:
        new_pts: List[SignalPoint] = [
            SignalPoint(Timestamp(0, 0, 0, 0, (pt.timestamp.to_secs() - sig.points[0].timestamp.to_secs()) / 60, 0),
                        pt.value) for i, pt in enumerate(sig.points)]
        sig.points = new_pts
    return sigs


def analyze_results(sigs: List[SampledSignal], b_distr: KDE_Distr, plot=True, file_name: str = None):
    LOGGER.info('Analyzing Uppaal results...')

    sigs = fix_sigs(sigs)
    upp_sigs, energy_ci = upp2sig.parse_upp_results()

    if plot:
        avg_sigs = [[sigs[0], upp_sigs[1][-1]], [sigs[1], upp_sigs[0][-1]], [sigs[2], upp_sigs[2][-1]]]
        min_sigs = [upp_sigs[1][0], upp_sigs[2][0]]
        max_sigs = [upp_sigs[1][1], upp_sigs[2][1]]
        pltr.double_plot(avg_sigs, file_name, min_sigs, max_sigs)

    energy_error = abs(sigs[2].points[-1].value - upp_sigs[2][-1].points[-1].value) / sigs[2].points[-1].value * 100
    in_minmax = upp_sigs[2][0].points[-1].value <= sigs[2].points[-1].value <= upp_sigs[2][1].points[-1].value

    in_interval = energy_ci[0] - energy_ci[1] <= sigs[2].points[-1].value <= energy_ci[0] + energy_ci[1]

    b_samples = b_distr.get_samples(N)

    if CS_VERSION == 'REAL':
        b_energy_samples = [s * len(sigs[2].points) / 60 for s in b_samples]
    else:
        b_energy_samples = [s * len(sigs[2].points) / 1000 * 1.4 for s in b_samples]

    b_avg_energy = sum(b_energy_samples) / len(b_energy_samples)
    b_error = abs(sigs[2].points[-1].value - b_avg_energy) / sigs[2].points[-1].value * 100
    b_in_minmax = min(b_energy_samples) <= sigs[2].points[-1].value <= max(b_energy_samples)

    LOGGER.info("-----------------------------------")
    LOGGER.info("-> RESULTS FOR: {}".format(file_name))
    LOGGER.info("REAL ENERGY CONSUMPTION: {:.4f}".format(sigs[2].points[-1].value))
    LOGGER.info("(L*_SHA) EST. ENERGY CONSUMPTION: {:.4f}".format(upp_sigs[2][-1].points[-1].value))
    LOGGER.info("(L*_SHA) ENERGY ESTIMATION ERROR: {:.4f}%".format(energy_error))
    LOGGER.info("(L*_SHA) IN EST. MIN/MAX: {}".format(in_minmax))
    LOGGER.info("(L*_SHA) EST. CONFIDENCE INT.: {}+-{}".format(energy_ci[0], energy_ci[1]))
    LOGGER.info("(L*_SHA) IN EST. CONFIDENCE INT.: {}".format(in_interval))
    LOGGER.info("(Benchmark) EST. ENERGY CONSUMPTION: {:.4f}".format(b_avg_energy))
    LOGGER.info("(Benchmark) ENERGY ESTIMATION ERROR: {:.4f}%".format(b_error))
    LOGGER.info("(Benchmark) IN EST. MIN/MAX: {}".format(b_in_minmax))
    LOGGER.info("-----------------------------------")


def analyze_results_GR3N(sigs: List[SampledSignal], b_distr: KDE_Distr, plot=True, file_name: str = None):
    """Analyze GR3N validation results comparing estimated vs actual temperature/thermal values.
    
    Args:
        sigs: List of actual signals from trace (typically: [state, temperature, cumulative_metric])
        b_distr: Benchmark distribution for temperature
        plot: Whether to generate plots
        file_name: Name of the trace file for reporting
    """
    LOGGER.info('Analyzing GR3N Uppaal results...')

    sigs = fix_sigs(sigs)

    try:
        # Use GR3N-specific parser for temperature data
        upp_sigs, metric_ci = upp2sig.parse_upp_results_GR3N()

        if not upp_sigs or not upp_sigs[0]:
            LOGGER.error("No temperature signals parsed from UPPAAL output")
            return

        LOGGER.info(f"Successfully parsed temperature signals: {len(upp_sigs[0])} runs")

    except Exception as e:
        LOGGER.error(f"Failed to parse GR3N Uppaal results: {e}")
        import traceback
        traceback.print_exc()
        return

    if plot:
        try:
            # For GR3N: typically [state, temperature/torque, cumulative]
            # Match signals appropriately
            avg_sigs = [[sigs[0], upp_sigs[0][-1]], [sigs[1], upp_sigs[1][-1]]]
            if len(sigs) > 2 and len(upp_sigs) > 2:
                avg_sigs.append([sigs[2], upp_sigs[2][-1]])
            
            min_sigs = [upp_sigs[0][0], upp_sigs[1][0]]
            max_sigs = [upp_sigs[0][1], upp_sigs[1][1]]
            if len(upp_sigs) > 2:
                min_sigs.append(upp_sigs[2][0])
                max_sigs.append(upp_sigs[2][1])
            
            pltr.double_plot(avg_sigs, file_name, min_sigs, max_sigs)
        except Exception as e:
            LOGGER.info(f"Plot generation skipped: {e}")

    # Calculate temperature/thermal metric error
    # Assuming index 1 is the main thermal metric (temperature/torque)
    if len(sigs) > 2 and len(upp_sigs) > 0 and len(sigs[2].points) > 0 and len(upp_sigs[0][-1].points) > 0:
        real_temp_final = sigs[2].points[-1].value
        est_temp_final = upp_sigs[0][-1].points[-1].value
        
        if real_temp_final != 0:
            temp_error = abs(real_temp_final - est_temp_final) / abs(real_temp_final) * 100
        else:
            temp_error = 0.0
        
        in_minmax = upp_sigs[0][0].points[-1].value <= real_temp_final <= upp_sigs[0][1].points[-1].value
        in_interval = metric_ci[0] - metric_ci[1] <= real_temp_final <= metric_ci[0] + metric_ci[1] if (metric_ci and metric_ci[0] != 0) else False
    else:
        LOGGER.info("Insufficient signal data for analysis")
        temp_error = 0.0
        in_minmax = False
        in_interval = False
        real_temp_final = 0.0
        est_temp_final = 0.0

    # Benchmark comparison
    b_samples = b_distr.get_samples(N)
    
    # For GR3N, adjust benchmark samples based on trace duration
    if len(sigs) > 2 and len(sigs[2].points) > 0:
        trace_duration_mins = len(sigs[2].points) / 60  # Approximate
        # Benchmark represents average temperature, scale by duration if needed
        b_temp_samples = b_samples  # For temperature, average is already meaningful
    else:
        b_temp_samples = b_samples
    
    b_avg_temp = sum(b_temp_samples) / len(b_temp_samples) if len(b_temp_samples) > 0 else 0.0
    
    if real_temp_final != 0:
        b_error = abs(real_temp_final - b_avg_temp) / abs(real_temp_final) * 100
    else:
        b_error = 0.0
    
    if len(b_temp_samples) > 0:
        b_in_minmax = min(b_temp_samples) <= real_temp_final <= max(b_temp_samples)
    else:
        b_in_minmax = False

    # Calculate MAE and RMSE for more detailed analysis
    if len(sigs) > 2 and len(upp_sigs) > 0:
        real_vals = [pt.value for pt in sigs[2].points]
        est_vals = [pt.value for pt in upp_sigs[0][-1].points]
        
        # Ensure same length
        min_len = min(len(real_vals), len(est_vals))
        real_vals = real_vals[:min_len]
        est_vals = est_vals[:min_len]
        
        if min_len > 0:
            mae = sum([abs(r - e) for r, e in zip(real_vals, est_vals)]) / min_len
            rmse = (sum([(r - e)**2 for r, e in zip(real_vals, est_vals)]) / min_len) ** 0.5
        else:
            mae = 0.0
            rmse = 0.0
    else:
        mae = 0.0
        rmse = 0.0

    LOGGER.info("-----------------------------------")
    LOGGER.info("-> GR3N VALIDATION RESULTS FOR: {}".format(file_name))
    LOGGER.info("REAL FINAL TEMPERATURE/METRIC: {:.4f}".format(real_temp_final))
    LOGGER.info("(L*_SHA) EST. TEMPERATURE/METRIC: {:.4f}".format(est_temp_final))
    LOGGER.info("(L*_SHA) TEMPERATURE ERROR: {:.4f}%".format(temp_error))
    LOGGER.info("(L*_SHA) MAE: {:.4f}".format(mae))
    LOGGER.info("(L*_SHA) RMSE: {:.4f}".format(rmse))
    # LOGGER.info("(L*_SHA) IN EST. MIN/MAX: {}".format(in_minmax))
    # LOGGER.info("(L*_SHA) EST. CONFIDENCE INT.: {}+-{}".format(metric_ci[0] if metric_ci else "N/A", metric_ci[1] if metric_ci else "N/A"))
    # LOGGER.info("(L*_SHA) IN EST. CONFIDENCE INT.: {}".format(in_interval))
    # LOGGER.info("(Benchmark) AVG TEMPERATURE: {:.4f}".format(b_avg_temp))
    # LOGGER.info("(Benchmark) TEMPERATURE ERROR: {:.4f}%".format(b_error))
    # LOGGER.info("(Benchmark) IN EST. MIN/MAX: {}".format(b_in_minmax))
    LOGGER.info("-----------------------------------")
