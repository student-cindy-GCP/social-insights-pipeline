
import os
import structlog

# 1. SETUP GLOBAL CONFIGURATION (Run this once at the top level)
IS_JSON_LOGGING = os.getenv("LOG_FORMAT") == "JSON"

processors = [
    structlog.processors.add_log_level,
    structlog.processors.TimeStamper(fmt="iso"),
]

if IS_JSON_LOGGING:
    def gcp_format(logger, method_name, event_dict):
        # Map 'level' to 'severity' for GCP icons (Blue/Orange/Red)
        if "level" in event_dict:
            event_dict["severity"] = event_dict.pop("level").upper()
        # Map 'event' to 'message' for the summary line in GCP
        if "event" in event_dict:
            event_dict["message"] = event_dict.pop("event")
        return event_dict

    processors.append(gcp_format)
    processors.append(structlog.processors.JSONRenderer())
else:
    processors.append(structlog.dev.ConsoleRenderer())

structlog.configure(
    processors=processors,
    logger_factory=structlog.PrintLoggerFactory(),
)

class LoggerMixin:
    
    @property
    def logger(self):
        if not hasattr(self, '_logger'):
            # This now inherits the global config defined above
            self._logger = structlog.get_logger(self.__class__.__name__)
        return self._logger
    