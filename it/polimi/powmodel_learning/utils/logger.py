import configparser
from enum import Enum
import sys
import os

config = configparser.ConfigParser()
config.sections()
config.read('./resources/config/config.ini')
config.sections()

TO_FILE = True if config['DEFAULT']['TO_FILE'] == 'True' else False
SAVE_PATH = config['RESULTS ANALYSIS']['REP_PATH']

SHA_NAME = sys.argv[2]


class LogLevel(Enum):
    INFO = 1
    DEBUG = 2
    WARNING = 3
    ERROR = 4
    MSG = 99

    def __str__(self):
        if self.value == 1:
            return 'INFO'
        elif self.value == 2:
            return 'DEBUG'
        elif self.value == 3:
            return 'WARNING'
        elif self.value == 4:
            return 'ERROR'
        elif self.value == 99:
            return 'MSG'
        else:
            return ''

    @staticmethod
    def parse_str(s):
        if s == 'INFO':
            return LogLevel.INFO
        elif s == 'DEBUG':
            return LogLevel.DEBUG
        elif s == 'WARNING':
            return LogLevel.WARNING
        elif s == 'ERROR':
            return LogLevel.ERROR
        elif s == 'MSG':
            return LogLevel.MSG
        else:
            return None


# INIT LOGGING LEVEL BASED ON CONFIG FILE
if 'LoggingLevel' in config['DEFAULT']:
    MIN_LOG_LEVEL = LogLevel.parse_str(config['DEFAULT']['LoggingLevel']).value
else:
    MIN_LOG_LEVEL = LogLevel.WARNING.value


#

# Global logger instance
_global_logger = None

class Logger:
    def __init__(self, speaker: str, model_name: str = None, output_dir: str = None):
        global _global_logger
        
        self.speaker = speaker
        self.format = "[{}] ({})\t{}"
        
        # Determine log file path
        if output_dir and model_name:
            self.log_path = os.path.join(output_dir, f"{model_name}.txt")
            # Set this as the global logger if output_dir is provided
            _global_logger = self
        elif model_name:
            self.log_path = SAVE_PATH.format(model_name)
        else:
            self.log_path = SAVE_PATH.format(SHA_NAME)
        
        # If a global logger exists and we're not setting one, use its path
        if _global_logger and not output_dir:
            self.log_path = _global_logger.log_path
        
        # Only clear the log file if we're the first/global logger
        if output_dir or not _global_logger:
            with open(self.log_path, 'w') as log:
                log.truncate(0)

    def info(self, msg):
        if MIN_LOG_LEVEL <= LogLevel.INFO.value:
            s = self.format.format(self.speaker, str(LogLevel.INFO), msg)
            print(s)
            if TO_FILE:
                with open(self.log_path, 'a') as log:
                    log.write(s + '\n')

    def debug(self, msg):
        if MIN_LOG_LEVEL <= LogLevel.DEBUG.value:
            s = self.format.format(self.speaker, str(LogLevel.DEBUG), msg)
            print(s)
            if TO_FILE:
                with open(self.log_path, 'a') as log:
                    log.write(s + '\n')

    def warn(self, msg):
        if MIN_LOG_LEVEL <= LogLevel.WARNING.value:
            s = self.format.format(self.speaker, str(LogLevel.WARNING), msg)
            print(s)
            if TO_FILE:
                with open(self.log_path, 'a') as log:
                    log.write(s + '\n')

    def error(self, msg):
        if MIN_LOG_LEVEL <= LogLevel.ERROR.value:
            s = self.format.format(self.speaker, str(LogLevel.ERROR), msg)
            print(s)
            if TO_FILE:
                with open(self.log_path, 'a') as log:
                    log.write(s + '\n')

    def msg(self, msg):
        if MIN_LOG_LEVEL <= LogLevel.MSG.value:
            s = self.format.format(self.speaker, str(LogLevel.MSG), msg)
            print(s)
            if TO_FILE:
                with open(self.log_path, 'a') as log:
                    log.write(s + '\n')
