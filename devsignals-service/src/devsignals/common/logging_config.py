import os
import structlog

def setup_logging():
    # Only configure once
    if structlog.is_configured():
        return

    # Check the ENV variable you set in your Dockerfile
    is_json = os.getenv("LOG_FORMAT") == "JSON"

    processors = [
        # Adds 'level' key (info, error, etc.)
        structlog.processors.add_log_level,
        # Adds ISO timestamp
        structlog.processors.TimeStamper(fmt="iso"),
        # Provides the name of the logger (e.g., devsignals.supervisor)
        structlog.processors.format_exc_info,
    ]

    if is_json:
        # Google Cloud specific mapping
        def gcp_format(_, __, event_dict):
            # Map 'level' to 'severity' for GCP colors
            if "level" in event_dict:
                event_dict["severity"] = event_dict.pop("level").upper()
            # Map 'event' to 'message' for the summary line
            if "event" in event_dict:
                event_dict["message"] = event_dict.pop("event")
            return event_dict

        processors.extend([
            gcp_format,
            structlog.processors.JSONRenderer()
        ])
    else:
        # Local development (pretty colors)
        processors.append(structlog.dev.ConsoleRenderer())

    structlog.configure(
        processors=processors,
        # Print to stdout/stderr (where Cloud Run looks)
        logger_factory=structlog.PrintLoggerFactory(),
        # Ensure loggers created at module-level pick up this config
        cache_logger_on_first_use=False,
    )