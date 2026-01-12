import configparser
import sys
from typing import List

from it.polimi.powmodel_learning.mgrs.TraceParser import get_timed_trace
from it.polimi.powmodel_learning.model.SHA import SHA
from it.polimi.powmodel_learning.utils.logger import Logger

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

CASE_STUDY = config['SUL CONFIGURATION']['CASE_STUDY']
CS_VERSION = config['SUL CONFIGURATION']['CS_VERSION']
N = int(config['MODEL VERIFICATION']['N'])
EPS = config['DEFAULT']['eps']

SPEED_RANGE = int(config['ENERGY CS']['SPEED_RANGE'])
MIN_SPEED = int(config['ENERGY CS']['MIN_SPEED'])
MAX_SPEED = int(config['ENERGY CS']['MAX_SPEED'])

LOGGER = Logger('UppaalModelGenerator')
logger = LOGGER  # Alias for convenience

SHA_NAME = sys.argv[1]

# Set template path based on case study
# For GR3N, use GR3N templates (same for both validation and model generation)
if CASE_STUDY == "GR3N":
    NTA_TPLT_PATH = config['MODEL GENERATION']['UPPAAL_TPLT_PATH'].format("GR3N")
else:
    NTA_TPLT_PATH = config['MODEL GENERATION']['UPPAAL_TPLT_PATH'].format(CS_VERSION)

NTA_TPLT_NAME = 'nta_template.xml'
NTA_TPLT_NAME_VAL = 'nta_template_val.xml'
MACHINE_TPLT_NAME = 'machine_sha_template.xml'
MACHINE_TPLT_NAME_VAL = 'machine_sha_template_val.xml'

LOCATION_TPLT = """<location id="{}" x="{}" y="{}">\n\t<name x="{}" y="{}">{}</name>
\t<label kind="invariant" x="{}" y="{}">P'==0 and E'==P</label>\n</location>\n"""

LOCATION_TPLT_VAL = """<location id="{}" x="{}" y="{}">\n\t<name x="{}" y="{}">{}</name></location>\n"""

# GR3N location template with flow condition invariant
LOCATION_TPLT_GR3N = """<location id="{}" x="{}" y="{}">\n\t<name x="{}" y="{}">{}</name>
\t<label kind="invariant" x="{}" y="{}">{}</label>\n</location>\n"""

if CS_VERSION.lower() == 'real':
    QUERY_TPLT = """E[<=TAU;{}](max: m_1.E/60)\nsimulate[<=TAU; {}]{m_1.w, m_1.P, m_1.E/60}"""
else:
    QUERY_TPLT = """E[<=TAU;{}](max: m_1.E)\nsimulate[<=TAU; {}]{m_1.w, m_1.P, m_1.E}"""

QUERY_TPLT_VAL = """A<>(p_1.next_i==N_E)"""

X_START = 0
X_MAX = 900
X_RANGE = 300
Y_START = 0
Y_RANGE = 300

EDGE_TPLT = """<transition>\n\t<source ref="{}"/>\n\t<target ref="{}"/>
\t<label kind="synchronisation" x="{}" y="{}">{}</label>
\t<label kind="assignment" x="{}" y="{}">set_vars({}, {}, {}, {}, {})</label>\n</transition>"""

EDGE_TPLT_VAL = """<transition>\n\t<source ref="{}"/>\n\t<target ref="{}"/>
\t<label kind="synchronisation" x="{}" y="{}">{}</label></transition>"""

SAVE_PATH = config['MODEL VERIFICATION']['UPPAAL_MODEL_PATH']
REPORT_PATH = config['RESULTS ANALYSIS']['REPORT_SAVE_PATH']


def sha_to_upp_tplt(learned_sha: SHA, validation=False):
    machine_path = NTA_TPLT_PATH + MACHINE_TPLT_NAME_VAL if validation else NTA_TPLT_PATH + MACHINE_TPLT_NAME
    with open(machine_path, 'r') as machine_tplt:
        lines = machine_tplt.readlines()
        learned_sha_tplt = ''.join(lines)

    locations_str = ''
    x = X_START
    y = Y_START
    for loc in learned_sha.locations:
        # Use sha_ prefix for location IDs to avoid collision with protocol template
        loc_id = 'sha_id' + str(loc.id)
        
        if validation:
            new_loc_str = LOCATION_TPLT_VAL.format(loc_id, x, y, x, y - 20, loc.name)
        else:
            new_loc_str = LOCATION_TPLT.format(loc_id, x, y, x, y - 20, loc.name, x, y - 30)

        loc.x = x
        loc.y = y
        locations_str += new_loc_str

        if loc.initial:
            # Use sha_ prefix for init ref
            learned_sha_tplt = learned_sha_tplt.replace('**INIT_ID**', loc_id)

        if x < X_MAX:
            x = x + X_RANGE
        else:
            x = X_START
            y = y + Y_RANGE
    learned_sha_tplt = learned_sha_tplt.replace('**LOCATIONS**', locations_str)

    edges_str = ''
    for edge in learned_sha.edges:
        # Use sha_ prefix for IDs to match location ID format
        start_id = 'sha_id' + str(edge.start.id)
        dest_id = 'sha_id' + str(edge.dest.id)
        x1, y1, x2, y2 = edge.start.x, edge.start.y, edge.dest.x, edge.dest.y
        mid_x = abs(x1 - x2) / 2 + min(x1, x2)
        mid_y = abs(y1 - y2) / 2 + min(y1, y2)
        if edge.sync == 'i_0?':
            s_speed = 'STOP'
        elif edge.sync == 'l?':
            s_speed = 'LOAD'
        elif edge.sync == 'u?':
            s_speed = 'UNLOAD'
        else:
            # FIXME: non funziona in tutti i casi credo, ma al momento non sono nelle condizioni giuste.
            range = int(edge.sync.split(']')[0].replace('m[', ''))
            s_speed = str((range + 1) * SPEED_RANGE)
        if validation:
            new_edge_str = EDGE_TPLT_VAL.format(start_id, dest_id, mid_x, mid_y, edge.sync)
        else:
            dest_fit_distr = [f_d for i_d, f_d in enumerate(learned_sha.fit_distr) if i_d == edge.dest.distr][0]
            new_edge_str = EDGE_TPLT.format(start_id, dest_id, mid_x, mid_y, edge.sync, mid_x, mid_y + 10, s_speed,
                                            '{:.2f}'.format(dest_fit_distr.min_x),
                                            '{:.2f}'.format(dest_fit_distr.max_x),
                                            '{:.2f}'.format(dest_fit_distr.max_pdf), edge.dest.distr)
        edges_str += new_edge_str
    learned_sha_tplt = learned_sha_tplt.replace('**TRANSITIONS**', edges_str)
    # TODO: anche questo da sistemare.
    speed = '_w;'
    learned_sha_tplt = learned_sha_tplt.replace('**SPEED**', speed)

    return learned_sha_tplt


def sha_to_upp_tplt_GR3N(learned_sha: SHA, validation=False):
    """Convert learned SHA to UPPAAL template for GR3N case study"""
    # Use the global NTA_TPLT_PATH which is already set correctly
    machine_path = NTA_TPLT_PATH + (MACHINE_TPLT_NAME_VAL if validation else MACHINE_TPLT_NAME)

    with open(machine_path, 'r') as machine_tplt:
        lines = machine_tplt.readlines()
        learned_sha_tplt = ''.join(lines)
    
    # Load flow conditions from GR3N.txt for non-validation mode
    flow_conditions = {}
    if not validation:
        flow_path = './resources/Validation/resources/flow_conditions/GR3N.txt'
        try:
            with open(flow_path, 'r') as f:
                lines = f.readlines()
                i = 0
                while i < len(lines):
                    if lines[i].strip().isdigit():
                        flow_id = int(lines[i].strip())
                        if i + 1 < len(lines):
                            flow_cond = lines[i + 1].strip()
                            flow_conditions[flow_id] = flow_cond
                            i += 2
                        else:
                            i += 1
                    else:
                        i += 1
            logger.info(f"Loaded {len(flow_conditions)} flow conditions: {flow_conditions}")
        except Exception as e:
            logger.warning(f"Could not load flow conditions from {flow_path}: {e}")

    locations_str = ''
    x = X_START
    y = Y_START

    # Track first location for initialization
    first_loc_id = None

    for loc in learned_sha.locations:
        # Use sha_ prefix for location IDs to avoid collision with protocol template
        loc_id = 'sha_id' + str(loc.id)
        
        if validation:
            new_loc_str = LOCATION_TPLT_VAL.format(loc_id, x, y, x, y - 20, loc.name)
        else:
            # For non-validation GR3N, add flow condition invariant
            flow_id = loc.flow if loc.flow is not None else 0
            flow_cond = flow_conditions.get(flow_id, "Temp'==0.0")  # Default to constant
            new_loc_str = LOCATION_TPLT_GR3N.format(loc_id, x, y, x, y - 20, loc.name,
                                                     x, y - 30, flow_cond)

        loc.x = x
        loc.y = y
        locations_str += new_loc_str

        if loc.initial:
            first_loc_id = loc.id

        if x < X_MAX:
            x = x + X_RANGE
        else:
            x = X_START
            y = y + Y_RANGE

    learned_sha_tplt = learned_sha_tplt.replace('**LOCATIONS**', locations_str)

    edges_str = ''

    # Map event names to event IDs for set_vars() calls
    event_to_id = {
        'W_ON': 0,
        'W_OFF': 1,
        'a_[0,100)': 2,
        'a_[100,200)': 3,
        'a_[200,300)': 4,
        'a_[300,+)': 5
    }

    for edge in learned_sha.edges:
        # Use sha_ prefix for IDs to match location ID format
        start_id = 'sha_id' + str(edge.start.id)
        dest_id = 'sha_id' + str(edge.dest.id)
        x1, y1, x2, y2 = edge.start.x, edge.start.y, edge.dest.x, edge.dest.y
        mid_x = abs(x1 - x2) / 2 + min(x1, x2)
        mid_y = abs(y1 - y2) / 2 + min(y1, y2)

        # Extract event sync (e.g., "W_ON?" -> "W_ON")
        sync_name = edge.sync.replace('?', '').replace('!', '')

        # Convert event name from DOT format to UPPAAL channel format
        # e.g., "a_[0,100)" -> "a__0_100", "a_[300,+)" -> "a__300_plus"
        uppaal_sync = sync_name
        if '[' in sync_name:
            # Replace brackets and special characters with underscores
            uppaal_sync = sync_name.replace('[', '_').replace(',', '_').replace(')', '').replace('+', 'plus')

        s_sync = uppaal_sync + '?'

        if validation:
            # For validation, we only need the synchronization label (no assignments)
            new_edge_str = EDGE_TPLT_VAL.format(start_id, dest_id, mid_x, mid_y, s_sync)
        else:
            # For full model, add set_vars() call with event_id, distr_id, flow_id
            event_id = event_to_id.get(sync_name, 0)
            distr_id = edge.dest.distr if edge.dest.distr is not None else -1
            flow_id = edge.dest.flow if edge.dest.flow is not None else -1
            
            # Generate edge with assignment
            new_edge_str = f"""<transition>
\t<source ref="{start_id}"/>
\t<target ref="{dest_id}"/>
\t<label kind="synchronisation" x="{mid_x}" y="{mid_y}">{s_sync}</label>
\t<label kind="assignment" x="{mid_x}" y="{mid_y + 15}">set_vars({event_id}, {distr_id}, {flow_id})</label>
</transition>"""
        
        edges_str += new_edge_str

    if first_loc_id is not None:
        # Use sha_ prefix for init ref to match location IDs
        learned_sha_tplt = learned_sha_tplt.replace('**INIT_ID**', 'sha_id' + str(first_loc_id))

    learned_sha_tplt = learned_sha_tplt.replace('**TRANSITIONS**', edges_str)

    return learned_sha_tplt


def generate_query_file(validation=False):
    with open(SAVE_PATH + SHA_NAME + '.q', 'w') as q_file:
        if validation:
            q_file.write(QUERY_TPLT_VAL)
        elif CASE_STUDY == "GR3N":
            # For GR3N full model: use SMC simulation query for temperature
            q_file.write('simulate [<=TAU] {m_1.Temp}')
        else:
            q_file.write(QUERY_TPLT.replace('{}', str(N)))


def generate_upp_model(learned_sha: SHA, trace_day: str, validation=False, tt=None, sigs=None, TAU=None):
    LOGGER.info("Starting Uppaal model generation...")

    # Learned SHA Management
    # Route to appropriate converter based on case study
    if CASE_STUDY == "GR3N":
        learned_sha_tplt = sha_to_upp_tplt_GR3N(learned_sha, validation)
        nta_path = NTA_TPLT_PATH + (NTA_TPLT_NAME_VAL if validation else NTA_TPLT_NAME)
    else:
        learned_sha_tplt = sha_to_upp_tplt(learned_sha, validation)
        nta_path = NTA_TPLT_PATH + (NTA_TPLT_NAME_VAL if validation else NTA_TPLT_NAME)

    with open(nta_path, 'r') as nta_tplt:
        lines = nta_tplt.readlines()
        nta_tplt = ''.join(lines)

    # For GR3N, replace machine template placeholders BEFORE inserting into NTA
    if CASE_STUDY == "GR3N":
        if validation:
            # Validation template has no placeholders - it's minimal (no distributions, no flows)
            pass
        else:
            # For full model, replace placeholders with actual distribution and flow access
            learned_sha_tplt = learned_sha_tplt.replace('TempValue = Normal(**DISTR_ACCESS**, **DISTR_ACCESS**);',
                                                          'TempValue = Normal(DISTR[distr_id][0], DISTR[distr_id][1]);')

            # For full model, we need flow assignment
            learned_sha_tplt = learned_sha_tplt.replace('**FLOW_ASSIGNMENT**',
                                                          'if(flow_id >= 0) {\n        flowRate = flow_id;\n    }')

    nta_tplt = nta_tplt.replace('**MACHINE**', learned_sha_tplt)

    # Learned Distributions Management
    if CASE_STUDY == "GR3N" and validation:
        # For GR3N validation, NO distributions or flows needed
        # Validation template is minimal - just trace replay
        pass

    elif CASE_STUDY == "GR3N" and not validation:
        # For GR3N full model (non-validation), populate real distributions from histogram
        import numpy as np

        # First, read the report file to find how many distributions exist
        with open(REPORT_PATH.format(SHA_NAME), 'r') as report_file:
            report_lines = report_file.readlines()

        # Find distribution names from report (lines between --LEARNED DISTRIBUTIONS-- and --FINAL OBSERVATION TABLE--)
        learned_distr_names = []
        in_distr_section = False
        for line in report_lines:
            if '--LEARNED DISTRIBUTIONS--' in line:
                in_distr_section = True
                continue
            if '--FINAL OBSERVATION TABLE--' in line:
                break
            if in_distr_section and line.strip().startswith('D_'):
                # Extract distribution name (e.g., "D_0(18.560714)" -> "D_0")
                distr_name = line.strip().split('(')[0]
                learned_distr_names.append(distr_name)

        LOGGER.info(f'Found {len(learned_distr_names)} distributions in report: {learned_distr_names}')

        # Set N_DISTR
        n_distr = len(learned_distr_names)
        nta_tplt = nta_tplt.replace('**N_DISTR**', str(n_distr))

        # Read histogram values to calculate actual mean and stddev
        histogram_path = f'./resources/Validation/resources/upp_results/{SHA_NAME}_histogram_values.txt'
        LOGGER.info(f'Reading histogram from: {histogram_path}')
        with open(histogram_path, 'r') as hist_file:
            hist_lines = hist_file.readlines()
        LOGGER.info(f'Read {len(hist_lines)} lines from histogram file')

        # Parse distributions from histogram file
        distributions = {}
        current_distr = None
        seen_distrs = set()

        for line in hist_lines:
            line = line.strip()
            if line.startswith('D_') and line.endswith(':'):
                distr_name = line[:-1]  # Remove the colon
                # Only collect the first occurrence of each distribution (avoid duplicates)
                if distr_name not in seen_distrs and distr_name in learned_distr_names:
                    current_distr = distr_name
                    distributions[current_distr] = []
                    seen_distrs.add(distr_name)
                elif distr_name in seen_distrs:
                    current_distr = None  # Stop collecting for this distribution
            elif current_distr and line:
                try:
                    distributions[current_distr].append(float(line))
                except ValueError:
                    pass

        LOGGER.info(f'Parsed {len(distributions)} distributions from histogram')

        # Generate distribution declarations with calculated mean and stddev
        # Use the order from the report file
        distr_decl_list = []
        distr_2d_values = []

        for i, distr_name in enumerate(learned_distr_names):
            if distr_name in distributions:
                values = np.array(distributions[distr_name])
                mean = np.mean(values)
                stddev = np.std(values, ddof=1) if len(values) > 1 else 1.0  # Use sample std dev
                distr_decl_list.append('const double {}[2] = {{{}, {}}};'.format(distr_name, mean, stddev))
                distr_2d_values.append('{{{}, {}}}'.format(mean, stddev))
                LOGGER.info(f'{distr_name}: mean={mean:.6f}, stddev={stddev:.6f}, n_samples={len(values)}')

        # Add 2D array for universal access: DISTR[distr_id][0] = mean, DISTR[distr_id][1] = stddev
        distr_2d_str = 'const double DISTR[N_DISTR][2] = {{{}}};\n'.format(', '.join(distr_2d_values))
        distr_decl_str = '\n'.join(distr_decl_list) + '\n' + distr_2d_str
        nta_tplt = nta_tplt.replace('**DISTR_DECL**', distr_decl_str)

        # Generate flow functions from learned_sha.flow_conditions
        flow_funcs = []
        flow_funcs.append('// Flow function mapping for temperature evolution')
        flow_funcs.append('// f_0: Constant temperature (no heat transfer) - Temp\' = 0')
        flow_funcs.append('double f_0(double temp) {')
        flow_funcs.append('    return 0.0;')
        flow_funcs.append('}')
        flow_funcs.append('')

        # Add additional flow functions based on flow_conditions
        if hasattr(learned_sha, 'flow_conditions'):
            for flow_id, flow_expr in learned_sha.flow_conditions.items():
                if flow_id == 0:
                    continue  # Already added f_0

                # Parse flow expression to generate function
                if 'T\'==0' in flow_expr:
                    continue  # Skip, already have f_0
                elif '10.0*t' in flow_expr:
                    flow_funcs.append('// f_{}: Linear temperature increase - Temp\' = 10.0'.format(flow_id))
                    flow_funcs.append('double f_{}(double temp) {{'.format(flow_id))
                    flow_funcs.append('    return 10.0;')
                    flow_funcs.append('}')
                    flow_funcs.append('')

        flow_func_str = '\n'.join(flow_funcs)
        nta_tplt = nta_tplt.replace('**FLOW_FUNCTIONS**', flow_func_str)

    elif CASE_STUDY != "GR3N":
        with open(REPORT_PATH.format(SHA_NAME), 'r') as report_file:
            content = report_file.readlines()
            start_i = content.index('--LEARNED DISTRIBUTIONS--\n')
            end_i = content.index('--FINAL OBSERVATION TABLE--\n')
            learned_distr_str = content[start_i:end_i]
            learned_distr_str = [l for l in learned_distr_str if l.startswith('D_')]
            learned_distr_str = [l.split('(')[1].replace(')\n', '') for l in learned_distr_str]
            # N. OF LEARNED DISTRIBUTIONS
            nta_tplt = nta_tplt.replace('**N_DISTR**', '{};\n'.format(len(learned_distr_str)))
            # N. OF KERNELS FOR EACH DISTR.
            kers_vect = '{' + ','.join([str(f_d.n_ker) for f_d in learned_sha.fit_distr]) + '};\n'
            nta_tplt = nta_tplt.replace('**KER_VECT**', kers_vect)
            # SIGMA FOR EACH DISTR
            sigma_vect = '{' + ','.join([str(f_d.h) for f_d in learned_sha.fit_distr]) + '};\n'
            nta_tplt = nta_tplt.replace('**H_VECT**', sigma_vect)
            # MEANS VECT. FOR EACH DISTR
            mu_vect: List[str] = []
            kde_switch: List[str] = []
            for i_d, f_d in enumerate(learned_sha.fit_distr):
                val_vect = '{' + ','.join([str(x) for x in f_d.mu_vec]) + '};'
                mu_vect.append('const double MU_{}[N_KER[{}]] = '.format(i_d, i_d) + val_vect)

                if i_d == 0:
                    case_str = 'if(d=={})'.format(i_d) + 'res = res + normal_pdf(MU_{}[i], SIGMA[d], x);'.format(i_d)
                else:
                    case_str = 'else if(d=={})'.format(i_d) + 'res = res + normal_pdf(MU_{}[i], SIGMA[d], x);'.format(i_d)
                kde_switch.append(case_str)
            nta_tplt = nta_tplt.replace('**MU_VECT**', '\n'.join(mu_vect))
            nta_tplt = nta_tplt.replace('**KDE_SWITCH**', '\n'.join(kde_switch))

    # Test Trace Management
    if tt is None and sigs is None:
        tt, sigs = get_timed_trace(trace_day)

    nta_tplt = nta_tplt.replace('**N_EVENTS**', str(len(tt)))

    # Handle trace formatting based on case study
    if CASE_STUDY == "GR3N":
        # GR3N: Map event names to integer IDs for TRACE array
        # Events from TraceParser will be: W_ON, W_OFF, A_0, A_1, A_2, A_3
        event_map = {
            'W_ON': '0',
            'W_OFF': '1',
            'A_0': '2',  # Corresponds to a_[0,100) - absorption 0-100A
            'A_1': '3',  # Corresponds to a_[100,200) - absorption 100-200A  
            'A_2': '4',  # Corresponds to a_[200,300) - absorption 200-300A
            'A_3': '5',  # Corresponds to a_[300,+) - absorption 300+A
        }

        LOGGER.info(f"Encoding GR3N trace with {len(tt)} events")
        
        tt_str = '{'
        times_str = '{'
        cumulative_time = 0.0

        for i, tup in enumerate(tt):
            time_delta = float(tup[0])
            cumulative_time += time_delta
            event_name = tup[1]

            # Map event name to integer ID
            event_id = event_map.get(event_name, None)
            
            # Log first few events for debugging
            if i < 5:
                LOGGER.debug(f"Event {i}: time={time_delta}, name='{event_name}', id={event_id}")
            
            # Handle unknown events
            if event_id is None:
                LOGGER.error(f"UNKNOWN EVENT '{event_name}' at index {i}! Valid events: {list(event_map.keys())}")
                LOGGER.error(f"This trace cannot be encoded. Skipping...")
                raise ValueError(f"Unknown GR3N event: '{event_name}'")
            
            tt_str += event_id
            # For validation: use integers (symbolic verification requirement)
            # For full model: use floats (SMC can handle doubles in guards)
            if validation:
                times_str += str(int(cumulative_time))
            else:
                times_str += str(cumulative_time)

            if i < len(tt) - 1:
                tt_str += ','
                times_str += ','

        tt_str += '}'
        times_str += '}'
        
        LOGGER.info(f"Generated TRACE array: {tt_str[:100]}..." if len(tt_str) > 100 else f"Generated TRACE array: {tt_str}")
    else:
        # ENERGY: Original format
        tt_str = '{'
        times_str = '{'
        for i, tup in enumerate(tt):
            tt_str += tup[1]
            if not validation:
                times_str += str(float(tup[0]) * 60)
            if i < len(tt) - 1:
                tt_str += ','
                if not validation:
                    times_str += ','
        tt_str += '}'
        times_str += '}'

    nta_tplt = nta_tplt.replace('**TRACE**', tt_str)
    nta_tplt = nta_tplt.replace('**TIMES**', times_str)

    if TAU is None:
        time_bound = max(sum([int(float(tup[0])) for tup in tt]), 60)
    else:
        time_bound = TAU

    if CS_VERSION.lower() == 'real':
        time_bound *= 60

    nta_tplt = nta_tplt.replace('**TIME_BOUND**', str(time_bound))

    nta_tplt = nta_tplt.replace('**EPS**', EPS)

    with open(SAVE_PATH + SHA_NAME + '.xml', 'w') as new_model:
        new_model.write(nta_tplt)

    LOGGER.info('Uppaal model successfully created.')

    generate_query_file(validation)

    LOGGER.info('Uppaal query file successfully created.')

    return sigs