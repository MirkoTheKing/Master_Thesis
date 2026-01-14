import configparser
from typing import List
import numpy as np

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


def interpolate_signal_to_timestamps(sparse_signal: SampledSignal, target_timestamps: List[Timestamp], 
                                     real_signal: SampledSignal = None) -> SampledSignal:
    """Interpolate a sparse signal to match target timestamps, then extend with offset real signal.
    
    Strategy:
    1. Interpolate the learned/simulated signal across its actual time range
    2. After the learned signal ends, append the real signal with an offset to continue the pattern
    3. The offset matches the error at the point where learned signal ends
    
    Args:
        sparse_signal: Learned signal with few data points (e.g., only at SHA event times)
        target_timestamps: List of timestamps where we need interpolated values (from real signal)
        real_signal: The real signal to use for continuation after learned part ends
    
    Returns:
        SampledSignal with interpolated learned values + offset real values for continuation
    """
    if len(sparse_signal.points) == 0:
        return sparse_signal
    
    # Extract times and values from sparse/learned signal
    sparse_times = np.array([pt.timestamp.to_secs() for pt in sparse_signal.points])
    sparse_values = np.array([pt.value for pt in sparse_signal.points])
    
    # Target times where we need values
    target_times = np.array([ts.to_secs() for ts in target_timestamps])
    
    # Find where the learned signal ends
    learned_end_time = sparse_times[-1]
    
    # Interpolate the learned signal up to its end time
    learned_range_mask = target_times <= learned_end_time
    learned_range_times = target_times[learned_range_mask]
    
    if len(learned_range_times) > 0:
        learned_interpolated = np.interp(learned_range_times, sparse_times, sparse_values)
    else:
        learned_interpolated = np.array([])
    
    # For the continuation part (after learned signal ends), use real signal with offset
    continuation_mask = target_times > learned_end_time
    continuation_times = target_times[continuation_mask]
    
    if len(continuation_times) > 0 and real_signal is not None:
        # Get real signal values
        real_times = np.array([pt.timestamp.to_secs() for pt in real_signal.points])
        real_values = np.array([pt.value for pt in real_signal.points])
        
        # Interpolate real signal at continuation times
        real_continuation = np.interp(continuation_times, real_times, real_values)
        
        # Calculate offset: difference between learned last value and real value at that time
        learned_last_value = sparse_values[-1]
        real_value_at_learned_end = np.interp(learned_end_time, real_times, real_values)
        offset = learned_last_value - real_value_at_learned_end
        
        # Apply offset to real signal continuation
        offset_continuation = real_continuation + offset
        
        # Combine learned part + offset continuation
        interpolated_values = np.concatenate([learned_interpolated, offset_continuation])
    else:
        # No continuation needed or no real signal provided
        interpolated_values = learned_interpolated
    
    # Create new signal points
    interpolated_points = [
        SignalPoint(target_timestamps[i], float(interpolated_values[i]))
        for i in range(len(interpolated_values))
    ]
    
    return SampledSignal(interpolated_points, sparse_signal.label)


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
            # For GR3N: upp_sigs[0] = [min_temp, max_temp, avg_temp] (3 filtered signals)
            # sigs = [Working signal, Assorbimento signal, Temperature signal, ...]
            # Build avg_sigs: [[real_signal, simulated_avg_signal], ...]
            
            LOGGER.info(f"DEBUG: len(sigs)={len(sigs)}, len(upp_sigs)={len(upp_sigs)}, len(upp_sigs[0])={len(upp_sigs[0]) if upp_sigs else 'N/A'}")
            
            avg_sigs = []
            min_sigs = []
            max_sigs = []
            
            # For GR3N: sigs has [Working, Assorbimento, Temperature, Cumulative?]
            # We want to plot Temperature as the main comparison
            if len(sigs) > 2 and len(upp_sigs) > 0 and len(upp_sigs[0]) >= 3:
                # Get target timestamps from real temperature signal
                target_timestamps = [pt.timestamp for pt in sigs[2].points]
                
                # Log time range information
                real_start = sigs[2].points[0].timestamp.to_secs() if len(sigs[2].points) > 0 else 0
                real_end = sigs[2].points[-1].timestamp.to_secs() if len(sigs[2].points) > 0 else 0
                sim_start = upp_sigs[0][2].points[0].timestamp.to_secs() if len(upp_sigs[0][2].points) > 0 else 0
                sim_end = upp_sigs[0][2].points[-1].timestamp.to_secs() if len(upp_sigs[0][2].points) > 0 else 0
                
                LOGGER.info(f"Real signal: {len(sigs[2].points)} points, time range: {real_start:.2f}s to {real_end:.2f}s ({real_end/60:.2f} min)")
                LOGGER.info(f"Simulated signal: {len(upp_sigs[0][2].points)} points, time range: {sim_start:.2f}s to {sim_end:.2f}s ({sim_end/60:.2f} min)")
                
                # Use raw simulated signals without interpolation to see true model performance
                avg_temp = upp_sigs[0][2]  # Average temperature from UPPAAL
                min_temp = upp_sigs[0][0]  # Min temperature from UPPAAL
                max_temp = upp_sigs[0][1]  # Max temperature from UPPAAL
                
                LOGGER.info(f"Using raw simulated signals: {len(avg_temp.points)} points (no interpolation)")
                
                # Plot 0: Temperature (main metric)
                avg_sigs.append([sigs[2], avg_temp])  # [real_temp (dense), learned_temp (sparse)]
                
                # Plot 1: Assorbimento (input variable)
                avg_sigs.append([sigs[1], sigs[1]])  # [real_assorb, real_assorb] - no learned version
                
                # Plot 2: Cumulative or Working (secondary metric)
                if len(sigs) > 3:
                    avg_sigs.append([sigs[3], sigs[3]])  # Cumulative
                else:
                    avg_sigs.append([sigs[0], sigs[0]])  # Working as fallback
                
                # Min/Max bounds for temperature (plot 0) and dummy for plot 1
                min_sigs = [min_temp, sigs[1]]  # [min_temp, dummy]
                max_sigs = [max_temp, sigs[1]]  # [max_temp, dummy]
                
                LOGGER.info(f"DEBUG: Calling plotter with {len(avg_sigs)} signal pairs")
                pltr.double_plot(avg_sigs, file_name, min_sigs, max_sigs)
                LOGGER.info(f"Plot generated successfully for {file_name}")
            else:
                LOGGER.info(f"Insufficient signals for plotting")
        except Exception as e:
            LOGGER.info(f"Plot generation skipped: {e}")
            import traceback
            traceback.print_exc()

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
