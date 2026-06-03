from __future__ import annotations  
from typing import TYPE_CHECKING
if TYPE_CHECKING:
    from devsignals.core.manager import Manager

from devsignals.common.logging_config import setup_logging
setup_logging()

import structlog
logger = structlog.get_logger(__name__)

import os
import importlib
import signal
import threading
from datetime import datetime, timezone


from devsignals.config import Config
from devsignals.database import Database

class Supervisor():

    def __init__(self, config_path: str):
        self._config_path = config_path
        self._config: Config | None = None
        self._database: Database | None = None
        self._managers: list[Manager] = []
        self._id: str = "UNKNOWN"
        self._is_ready: bool = False
        self._running: bool = True  # Controlled by SIGTERM
        self._stop_event = threading.Event()

    @property
    def id(self):
        return self._id

    def setup(self):
        #init shared config and database
        self._config = Config(self._config_path)
        self._id = self._config.supervisor_id
        self._database = Database()

        # init managers 
        manager_configs = self._config.get_managers() 
        for key, value in manager_configs.items():
            manager = self._build_manager(key, value)
            self._managers.append(manager)
            logger.info(
                "manager_added",
                name = f"{manager.__class__.__module__}.{manager.__class__.__name__}"
            )
        
        # Register shutdown signals
        signal.signal(signal.SIGTERM, self.handle_shutdown)
        signal.signal(signal.SIGINT, self.handle_shutdown)

        # supervisor is ready to start
        self._is_ready = True

    def handle_shutdown(self, signum, frame):
        logger.warning("shutdown_signal_received", signal=signum)
        self._running = False
        self._stop_event.set()
        
    def _build_manager(self, key, config) -> Manager:
        """Helper for handle dynamic imports."""
        module_path, class_name = config["class_path"].rsplit('.', 1)
        module = importlib.import_module(module_path)
        manager_class = getattr(module, class_name)
        
        return manager_class(
            id=key, 
            params=config["params"],
            database=self._database,
            supervisor_id=self.id,
            config=self._config,
            stop_event=self._stop_event
        )

    def start(self):
        """Main thread loop."""   
        if not self._is_ready:
            raise RuntimeError("Supervisor must be setup() before calling start()")

        # start each manager
        for manager in self._managers:
            manager.start()

        while self._running:
            self._last_heartbeat = datetime.now(timezone.utc)
            logger.info(
                "supervisor_hearbeart",
                id=self.id,
                managers=len(self._managers)
            ) 
            for manager in self._managers:
                if not manager.is_alive():
                    logger.error("manager_unhealthy", **manager.status_report)
                    manager.start()
            interrupted = self._stop_event.wait(timeout=10)
            if interrupted:
                logger.info("sleep_interrupted_by_shutdown")
                break 

        # triggered only if signal is raised
        self.clean_up()
    
    def clean_up(self):
        logger.info("supervisor_cleanup_started")

        for manager in self._managers:
            try:
                manager.stop() 
            except Exception as e:
                logger.error("error_stopping_manager", id=manager.id, error=str(e))
        
        logger.info("supervisor_cleanup_complete")

def main():
    supervisor = None
    try:
        config_path = os.getenv("DEVSIGNALS_CONFIG", "config_test.yaml")
        supervisor = Supervisor(config_path=config_path)
        supervisor.setup()
        supervisor.start()
    except KeyboardInterrupt:
        logger.info(
            "supervisor_stopping", 
            reason="manual_interrupt"
        )
    except Exception as e:
        s_id = supervisor.id if supervisor else "UNKNOWN"
        logger.critical(
            "supervisor_crashed", 
            error=repr(e), 
            supervisor_id=s_id, 
            exc_info=True
        )
    finally:
        if supervisor:
            logger.info("main_final_cleanup_sequence")
            supervisor.clean_up()

if __name__ == "__main__":
    main()