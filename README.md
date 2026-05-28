# BookmarkGardener

A command-line utility that helps you maintain a clean and organized browser bookmark collection. It processes exported browser bookmark HTML files, extracting URL and title information. The core functionality includes identifying and deduplicating entries based on unique URLs, preventing redundant entries that accumulate over time. Optionally, it can perform network requests to detect broken or unreachable links, providing insights into stale resources. Finally, it generates a refined output, either as a new, cleaned HTML file compatible with browser imports, or a structured summary report in CSV format. This tool aims to significantly improve digital hygiene by removing clutter, ensuring your saved web resources are current, accessible, and free from duplicates, thereby enhancing your browsing and research efficiency. It is built entirely with common Python libraries, making it easy to set up and use without any complex dependencies or frameworks.

## Table of Contents

- [Installation](#installation)
- [Usage](#usage)
- [Project Structure](#project-structure)
- [Modules](#modules)
- [Future Work](#future-work)
- [License](#license)

## Installation

```bash
git clone <repo-url>
cd bookmarkgardener
pip install -r requirements.txt
```

## Usage

```bash
python main.py
```

Run the main entry point to start BookmarkGardener.

## Project Structure

```
├── cli.py
├── core.py
├── link_validator.py
├── output_writer.py
├── config_manager.py
├── data_models.py
├── html_parser.py
├── bookmark_statistics.py
├── requirements.txt
└── README.md
```

## Modules

- **cli**: Core module for cli functionality.
- **core**: Core module for core functionality.
- **network**: Core module for network functionality.
- **output**: Core module for output functionality.

## Future Work

- [ ] Add comprehensive test suite
- [ ] Implement CI/CD pipeline
- [ ] Add Docker support
- [ ] Improve error handling and edge cases
- [ ] Add configuration documentation
- [ ] Performance optimization

## License

This project is licensed under the MIT License.
