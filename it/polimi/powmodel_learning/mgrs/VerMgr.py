import configparser
import subprocess
from datetime import datetime

from it.polimi.powmodel_learning.utils.logger import Logger

config = configparser.ConfigParser()
config.read('./resources/config/config.ini')
config.sections()

SCRIPT_PATH = config['MODEL VERIFICATION']['UPPAAL_SCRIPT_PATH']
UPPAAL_PATH = config['MODEL VERIFICATION']['UPPAAL_PATH']
UPPAAL_XML_PATH = config['MODEL VERIFICATION']['UPPAAL_MODEL_PATH']
MODEL_EXT = '.xml'
UPPAAL_Q_PATH = config['MODEL VERIFICATION']['UPPAAL_QUERY_PATH']
QUERY_EXT = '.q'
UPPAAL_OUT_PATH = config['MODEL VERIFICATION']['UPPAAL_OUT_PATH']

LOGGER = Logger('VerificationManager')


def get_ts():
    ts = datetime.now()
    ts_split = str(ts).split('.')[0]
    ts_str = ts_split.replace('-', '_')
    ts_str = ts_str.replace(' ', '_')
    return ts_str


def run_exp(scen_name):
    LOGGER.info('Starting verification...')
    res_name = scen_name  # + '_' + get_ts()
    # Quote all paths to handle spaces in directory names
    cmd = '"{}" "{}" "{}" "{}" "{}"'.format(
        SCRIPT_PATH,
        UPPAAL_PATH,
        UPPAAL_XML_PATH + scen_name + MODEL_EXT,
        UPPAAL_XML_PATH + scen_name + QUERY_EXT,
        UPPAAL_OUT_PATH.format(res_name))
    subprocess.run(cmd, shell=True)
    LOGGER.info('Verification complete.')


def run_smc_simulation(scen_name):
    """Run UPPAAL SMC simulation directly (bypasses batch file for proper output capture)"""
    LOGGER.info('Starting SMC simulation...')
    res_name = scen_name

    # Build UPPAAL command directly with -s flag for SMC
    verifyta_exe = UPPAAL_PATH + '\\verifyta.exe'
    model_file = UPPAAL_XML_PATH + scen_name + MODEL_EXT
    query_file = UPPAAL_XML_PATH + scen_name + QUERY_EXT
    output_file = UPPAAL_OUT_PATH.format(res_name)

    # Run verifyta directly with -s flag for SMC
    cmd = [verifyta_exe, '-s', model_file, query_file]

    try:
        # Capture both stdout and stderr
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        # Write combined output to file
        with open(output_file, 'w') as f:
            f.write(result.stdout)
            if result.stderr:
                f.write('\n--- STDERR ---\n')
                f.write(result.stderr)

        LOGGER.info(f'SMC simulation complete. Output saved to {output_file}')

        if result.returncode != 0:
            LOGGER.warn(f'SMC returned non-zero exit code: {result.returncode}')

    except subprocess.TimeoutExpired:
        LOGGER.error('SMC simulation timed out after 300 seconds')
    except Exception as e:
        LOGGER.error(f'Error running SMC simulation: {e}')
