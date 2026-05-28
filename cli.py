import argparse
import os

def parse_args():
    """
    Parses command-line arguments for the BookmarkGardener utility.

    Returns:
        argparse.Namespace: An object containing the parsed arguments.
    """
    parser = argparse.ArgumentParser(
        prog="bookmark-gardener",
        description="A command-line utility to clean and organize browser bookmarks.",
        epilog="Enhance your digital hygiene by removing clutter and ensuring your saved web resources are current and accessible."
    )

    parser.add_argument(
        "-i", "--input",
        type=str,
        required=True,
        help="Path to the exported browser bookmark HTML file (e.g., bookmarks.html)."
    )

    parser.add_argument(
        "-o", "--output",
        type=str,
        default=None,
        help="Path for the output file. If not specified, a default name will be derived from the input file "
             "(e.g., 'bookmarks_cleaned.html' or 'bookmarks_report.csv') and placed in the current directory."
    )

    parser.add_argument(
        "-f", "--format",
        type=str,
        choices=["html", "csv"],
        default="html",
        help="Specify the output format: 'html' for a new bookmark HTML file (default), or 'csv' for a structured report."
    )

    parser.add_argument(
        "-c", "--check-broken",
        action="store_true",
        help="Enable network requests to check for broken or unreachable links. "
             "Note: This can significantly increase processing time and requires an active internet connection."
    )

    parser.add_argument(
        "-d", "--dry-run",
        action="store_true",
        help="Perform all processing and show potential output, but do not write any files to disk."
    )

    parser.add_argument(
        "-v", "--verbose",
        action="store_true",
        help="Enable verbose output for more detailed logging during processing."
    )

    args = parser.parse_args()

    # Post-processing: Set default output file if not provided
    if args.output is None:
        input_filename = os.path.basename(args.input)
        input_base, _ = os.path.splitext(input_filename)
        
        if args.format == "html":
            args.output = f"{input_base}_cleaned.html"
        elif args.format == "csv":
            args.output = f"{input_base}_report.csv"
        # The default output path is just the filename, implying it will be written to the current
        # working directory unless the calling script explicitly prepends a path.

    return args