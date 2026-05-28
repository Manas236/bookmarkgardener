import os

class ConfigManager:
    """
    Manages configuration settings for the BookmarkGardener application.
    """

    def __init__(self, config_file="config.ini"):
        """
        Initializes the ConfigManager.

        Args:
            config_file (str): The path to the configuration file.
        """
        self.config_file = config_file
        self.config = {}
        self._load_config()

    def _load_config(self):
        """
        Loads configuration settings from the specified file.
        If the file does not exist, it initializes with default settings.
        """
        if os.path.exists(self.config_file):
            try:
                with open(self.config_file, 'r') as f:
                    for line in f:
                        line = line.strip()
                        if line and not line.startswith('#'):
                            key, value = line.split('=', 1)
                            self.config[key.strip()] = value.strip()
            except Exception as e:
                print(f"Error loading configuration file '{self.config_file}': {e}")
                # Fallback to defaults if file is corrupted or unreadable
                self._set_default_config()
        else:
            self._set_default_config()
            self._save_config()

    def _set_default_config(self):
        """
        Sets the default configuration settings.
        """
        self.config = {
            'output_format': 'html',  # 'html' or 'csv'
            'check_links': 'false',   # 'true' or 'false'
            'timeout_seconds': '10',
            'output_file': 'cleaned_bookmarks', # base name for output file
            'log_level': 'info',      # e.g., 'debug', 'info', 'warning', 'error'
        }

    def _save_config(self):
        """
        Saves the current configuration settings to the configuration file.
        """
        try:
            with open(self.config_file, 'w') as f:
                for key, value in self.config.items():
                    f.write(f"{key}={value}\n")
        except Exception as e:
            print(f"Error saving configuration file '{self.config_file}': {e}")

    def get(self, key, default=None):
        """
        Retrieves a configuration value by its key.

        Args:
            key (str): The configuration key.
            default: The default value to return if the key is not found.

        Returns:
            The configuration value or the default value.
        """
        return self.config.get(key, default)

    def set(self, key, value):
        """
        Sets or updates a configuration value.

        Args:
            key (str): The configuration key.
            value: The new configuration value.
        """
        self.config[key] = str(value)
        self._save_config()

    def is_check_links_enabled(self):
        """
        Checks if link checking is enabled.

        Returns:
            bool: True if link checking is enabled, False otherwise.
        """
        return self.get('check_links', 'false').lower() == 'true'

    def get_timeout_seconds(self):
        """
        Gets the network request timeout in seconds.

        Returns:
            int: The timeout in seconds. Returns 10 if not configured or invalid.
        """
        try:
            timeout = int(self.get('timeout_seconds', '10'))
            return max(1, timeout) # Ensure timeout is at least 1 second
        except ValueError:
            return 10

    def get_output_format(self):
        """
        Gets the desired output format.

        Returns:
            str: The output format ('html' or 'csv'). Defaults to 'html'.
        """
        return self.get('output_format', 'html').lower()

    def get_output_base_filename(self):
        """
        Gets the base filename for the output.

        Returns:
            str: The base filename. Defaults to 'cleaned_bookmarks'.
        """
        return self.get('output_file', 'cleaned_bookmarks')

    def get_log_level(self):
        """
        Gets the log level.

        Returns:
            str: The log level (e.g., 'debug', 'info'). Defaults to 'info'.
        """
        return self.get('log_level', 'info').lower()