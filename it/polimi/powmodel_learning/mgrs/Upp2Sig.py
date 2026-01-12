import configparser
import sys
import traceback
from typing import List, Dict, Tuple
from tqdm import tqdm
from it.polimi.powmodel_learning.model.sigfeatures import SignalPoint, SampledSignal, Timestamp
from it.polimi.powmodel_learning.utils.logger import Logger

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

LOGGER = Logger("Uppaal Results Manager")

UPPAAL_OUT_PATH = config['MODEL VERIFICATION']['UPPAAL_OUT_PATH']
SHA_NAME = sys.argv[1]
CASE_STUDY = config['SUL CONFIGURATION']['CASE_STUDY']


def parse_signal(input: str, label: str):
    pts: List[SignalPoint] = []

    lines = input.split(' ')
    lines = [l.replace('(', '').replace(')', '') for l in lines]
    tuples = [(float(l.split(',')[0]), float(l.split(',')[1])) for l in lines]

    for tup in tuples:
        pts.append(SignalPoint(Timestamp(0, 0, 0, 0, round(tup[0]), 0), tup[1]))

    return SampledSignal(pts, label)


def fix_signal(sig: SampledSignal):
    new_pts: Dict[Tuple[int, int], float] = {}

    for t in range(sig.points[-1].timestamp.min + 1):
        pt = [x.value for x in sig.points if x.timestamp.min == t]
        if len(pt) == 0:
            for secs in range(60):
                new_pts[(t, secs)] = new_pts[(t - 1, secs)]
        else:
            for secs in range(60):
                new_pts[(t, secs)] = pt[-1]

    sig.points = [SignalPoint(Timestamp(0, 0, 0, 0, tup[0], tup[1]), new_pts[tup]) for tup in new_pts]

    return sig


def filter_signals(signals: List[List[SampledSignal]]):
    filtered_sigs: List[List[SampledSignal]] = []

    for i_sig, sig_type in enumerate(signals):
        filtered_sigs.append([])
        min_sig_pts: List[SignalPoint] = []
        max_sig_pts: List[SignalPoint] = []
        avg_sig_pts: List[SignalPoint] = []

        if i_sig == 0:  # spindle speed has no variability
            min_sig_pts = sig_type[0].points
            max_sig_pts = sig_type[0].points
            avg_sig_pts = sig_type[0].points
        else:
            for i_pt, pt in tqdm(enumerate(sig_type[0].points)):
                pts_same_time = [sig.points[i_pt].value for sig in sig_type]
                min_sig_pts.append(SignalPoint(pt.timestamp, min(pts_same_time)))
                max_sig_pts.append(SignalPoint(pt.timestamp, max(pts_same_time)))
                avg_sig_pts.append(SignalPoint(pt.timestamp, sum(pts_same_time) / len(pts_same_time)))

        min_sig = SampledSignal(min_sig_pts, sig_type[0].label)
        max_sig = SampledSignal(max_sig_pts, sig_type[0].label)
        avg_sig = SampledSignal(avg_sig_pts, sig_type[0].label)
        filtered_sigs[-1] = [min_sig, max_sig, avg_sig]

    return filtered_sigs


def parse_upp_results():
    sig_labels_upp = ['m_1.w', 'm_1.P', 'm_1.E']
    sig_labels_cl = ['w', 'P', 'E']

    signals: List[List[SampledSignal]] = []

    try:
        with open(UPPAAL_OUT_PATH.format(SHA_NAME), 'r') as res_file:
            lines = res_file.readlines()

            e_line = [l for l in lines if l.startswith('Values in ')][0]
            e_line = e_line.split('mean=')[1].split(':')[0]
            energy_ci = (float(e_line.split(' steps=')[0]), float(e_line.split(' steps=')[1]))

            for key_i, key in enumerate(sig_labels_upp):
                signals.append([])
                sig_lines_start_i = [i for i, l in enumerate(lines) if l.__contains__(key)][0] + 1
                if key_i < len(sig_labels_upp) - 1:
                    sig_lines_end_i = [i for i, l in enumerate(lines) if l.__contains__(sig_labels_upp[key_i + 1])][0]
                else:
                    sig_lines_end_i = len(lines)

                sig_lines = lines[sig_lines_start_i:sig_lines_end_i]

                for line in sig_lines:
                    line = line.split(': ')[1].replace('\n', '')
                    upp_signal = parse_signal(line, sig_labels_cl[key_i])
                    signals[key_i].append(fix_signal(upp_signal))
    except IndexError:
        traceback.print_exc()

    signals = filter_signals(signals)

    return signals, energy_ci


def parse_upp_results_GR3N():
    """Parse UPPAAL SMC simulation results for GR3N case study (temperature data)"""
    signals: List[List[SampledSignal]] = []

    try:
        with open(UPPAAL_OUT_PATH.format(SHA_NAME), 'r') as res_file:
            lines = res_file.readlines()

        # Find the temperature data line (format: "m_1.Temp:")
        temp_header_idx = None
        for i, line in enumerate(lines):
            if 'm_1.Temp:' in line:
                temp_header_idx = i
                break

        if temp_header_idx is None:
            LOGGER.error("Could not find temperature data in UPPAAL output")
            return [[]], None

        # Parse simulation runs (format: "[0]: (time,temp) (time,temp) ...")
        signals.append([])  # Only one signal type: temperature

        for i in range(temp_header_idx + 1, len(lines)):
            line = lines[i].strip()
            if not line or not line.startswith('['):
                break  # End of temperature data

            # Extract the data part after "]: "
            if ']: ' in line:
                data_part = line.split(']: ')[1]
                temp_signal = parse_signal(data_part, 'Temp')
                signals[0].append(temp_signal)

        LOGGER.info(f"Parsed {len(signals[0])} temperature simulation runs")

        # Filter signals to get min, max, avg
        if signals[0]:
            filtered_signals = filter_signals(signals)
            return filtered_signals, None  # No energy_ci for GR3N
        else:
            LOGGER.error("No temperature signals parsed")
            return [[]], None

    except Exception as e:
        LOGGER.error(f"Error parsing GR3N results: {e}")
        traceback.print_exc()
        return [[]], None
