import configparser
from typing import List, Tuple

from it.polimi.powmodel_learning.model.lshafeatures import FlowCondition, NormalDistribution, RealValuedVar
from it.polimi.powmodel_learning.model.sigfeatures import Event, Timestamp
from it.polimi.powmodel_learning.model.sul_functions import parse_data, label_event, get_power_param, is_chg_pt
from it.polimi.powmodel_learning.model.sulfeatures import SystemUnderLearning

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

CS_VERSION = config['SUL CONFIGURATION']['CS_VERSION']
CASE_STUDY = config['SUL CONFIGURATION']['CASE_STUDY']

# ENERGY Configuration (used when CASE_STUDY != 'GR3N')
if CASE_STUDY != 'GR3N':
    SPEED_RANGE = int(config['ENERGY CS']['SPEED_RANGE'])
    MIN_SPEED = int(config['ENERGY CS']['MIN_SPEED'])
    MAX_SPEED = int(config['ENERGY CS']['MAX_SPEED'])

if CASE_STUDY == 'GR3N':
    # GR3N Configuration
    ASSORBIMENTO_RANGE = int(config['GR3N CS']['ASSORBIMENTO_RANGE'])
    MIN_ASSORBIMENTO = int(config['GR3N CS']['MIN_ASSORBIMENTO'])
    MAX_ASSORBIMENTO = int(config['GR3N CS']['MAX_ASSORBIMENTO'])

    def assorbimento_model(interval: List[Timestamp], A_0):
        return [A_0] * len(interval)

    # Define flow conditions for GR3N
    on_fc: FlowCondition = FlowCondition(0, assorbimento_model)

    # Define distributions
    off_distr = NormalDistribution(0, 0.0, 0.0)

    model2distr = {0: []}
    assorbimento_var = RealValuedVar([on_fc], [], model2distr, label='Assorbimento')

    # Define events for GR3N
    events: List[Event] = []
    
    # W_ON event (first event, always index 0)
    events.append(Event('', 'W_ON', 'W_ON'))
    
    # Assorbimento range events
    for i in range(MIN_ASSORBIMENTO, MAX_ASSORBIMENTO, ASSORBIMENTO_RANGE):
        if i < MAX_ASSORBIMENTO - ASSORBIMENTO_RANGE:
            new_guard = '{}<=A<{}'.format(i, i + ASSORBIMENTO_RANGE)
        else:
            new_guard = '{}<=A'.format(i)
        events.append(Event(new_guard, 'assorbimento_{}'.format(i), 'A_{}'.format(len(events) - 1)))
    
    # W_OFF event (last event)
    events.append(Event('', 'W_OFF', 'W_OFF'))

    DRIVER_SIG = ['Working', 'Assorbimento']
    DEFAULT_M = 0
    DEFAULT_DISTR = 0

    args = {'name': 'gr3n', 'driver': DRIVER_SIG, 'default_m': DEFAULT_M, 'default_d': DEFAULT_DISTR}
    energy_cs = SystemUnderLearning([assorbimento_var], events, parse_data, label_event, get_power_param, is_chg_pt, args=args)

elif CS_VERSION == 'REAL':
    def pwr_model(interval: List[Timestamp], P_0):
        interval = [ts.to_secs() for ts in interval]
        AVG_PW = 1.0
        return [AVG_PW] * len(interval)


    # define flow conditions
    on_fc: FlowCondition = FlowCondition(0, pwr_model)

    # define distributions
    off_distr = NormalDistribution(0, 0.0, 0.0)

    model2distr = {0: []}
    power = RealValuedVar([on_fc], [], model2distr, label='P')

    # define events
    events: List[Event] = []
    for i in range(MIN_SPEED, MAX_SPEED, SPEED_RANGE):
        if i < MAX_SPEED - SPEED_RANGE:
            new_guard = '{}<=w<{}'.format(i, i + SPEED_RANGE)
        else:
            new_guard = '{}<=w'.format(i)
        events.append(Event(new_guard, 'start', 'm_{}'.format(len(events))))

    spindle_off = Event('', 'stop', 'i_0')

    events.append(spindle_off)
    events.append(Event('', 'load', 'l'))
    events.append(Event('', 'unload', 'u'))

    DRIVER_SIG = ['w', 'pr', 'wd']
    DEFAULT_M = 0
    DEFAULT_DISTR = 0

    args = {'name': 'energy', 'driver': DRIVER_SIG, 'default_m': DEFAULT_M, 'default_d': DEFAULT_DISTR}
    energy_cs = SystemUnderLearning([power], events, parse_data, label_event, get_power_param, is_chg_pt, args=args)
else:
    def pwr_model(interval: List[Timestamp], P_0):
        interval = [ts.to_secs() for ts in interval]
        AVG_PW = 1.0
        return [AVG_PW] * len(interval)


    # define flow conditions
    on_fc: FlowCondition = FlowCondition(0, pwr_model)

    # define distributions
    off_distr = NormalDistribution(0, 0.0, 0.0)

    model2distr = {0: []}
    power = RealValuedVar([on_fc], [], model2distr, label='P')

    # define events
    events: List[Event] = []
    for i in range(MIN_SPEED, MAX_SPEED, SPEED_RANGE):
        if i < MAX_SPEED - SPEED_RANGE:
            new_guard = '{}<=w<{}'.format(i, i + SPEED_RANGE)
        else:
            new_guard = '{}<=w'.format(i)
        events.append(Event(new_guard, 'start', 'm_{}'.format(len(events))))

    spindle_off = Event('', 'stop', 'i_0')

    events.append(spindle_off)

    events.append(Event('', 'load', 'l'))
    events.append(Event('', 'unload', 'u'))

    DRIVER_SIG = ['w', 'pr']
    #DRIVER_SIG = ['w', 'pr', 'id', 'wd']
    DEFAULT_M = 0
    DEFAULT_DISTR = 0

    args = {'name': 'energy', 'driver': DRIVER_SIG, 'default_m': DEFAULT_M, 'default_d': DEFAULT_DISTR}
    energy_cs = SystemUnderLearning([power], events, parse_data, label_event, get_power_param, is_chg_pt, args=args)

TEST_PATH = config['MODEL GENERATION']['TRACE_PATH']


def get_timed_trace(input_file_name: str):
    energy_cs.process_data(TEST_PATH.format(input_file_name))
    tt = energy_cs.timed_traces[-1]
    tt_tup: List[Tuple[str, str]] = []

    # if len(tt) > 0 and tt.t[0].min > 0:
    #    # FIXME: non mi convince.
    #    tt.t = [Timestamp(tt.t[0].year, tt.t[0].month, tt.t[0].day, tt.t[0].hour, 0, 0)] + tt.t
    #    tt.e = [Event('', '', 'i_0')] + tt.e

    for i, event in enumerate(tt.e):
        if CASE_STUDY == 'GR3N':
            # For GR3N, keep the full event symbol (W_ON, W_OFF, A_0, A_1, etc.)
            e_sym = event.symbol
        elif event.symbol == 'i_0':
            e_sym = 'STOP'
        elif event.symbol == 'l':
            e_sym = 'LOAD'
        elif event.symbol == 'u':
            e_sym = 'UNLOAD'
        else:
            # For ENERGY, extract the range number (e.g., 'm_5' -> '5')
            e_sym = event.symbol.split('_')[1]
        
        if i == 0:
            diff_t = 0.0
        else:
            diff_t = ((tt.t[i].to_secs() - tt.t[0].to_secs()) - (tt.t[i - 1].to_secs() - tt.t[0].to_secs())) / 60

        tt_tup.append((str(diff_t), e_sym))

    # For GR3N: return [Working, Assorbimento, Temperature, Cumulative]
    # For ENERGY: return [w, pr, cumulative] (skips index 2)
    if CASE_STUDY == 'GR3N':
        return tt_tup, [energy_cs.signals[-1][0], energy_cs.signals[-1][1], energy_cs.signals[-1][2], energy_cs.signals[-1][3]]
    else:
        return tt_tup, [energy_cs.signals[-1][0], energy_cs.signals[-1][1], energy_cs.signals[-1][3]]
