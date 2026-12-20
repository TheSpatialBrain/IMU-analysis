#' Print a framed welcome banner on project load
#'
#' @param msg_list Optional character vector or list of extra lines to append
#'   to the default welcome banner.
#' @param path Optional project path to include in the banner.
#' @param host Optional host name override (defaults to `nodename`).
#' @param os Optional OS name override (defaults to `sysname`).
#'
#' @return Invisibly returns the formatted character lines.
#' @export
generate_welcome_msg <- function(msg_list = NULL,
                                 path = NULL,
                                 host = Sys.info()[["nodename"]],
                                 os = Sys.info()[["sysname"]]) {
  default_lines <- c(
    "Project name: IMU-analysis",
    paste0("Welcome at ", format(Sys.time(), "%Y-%m-%d %H:%M:%S %Z"), " on ", host),
    if (!is.null(os) && nzchar(os)) paste0("OS: ", os),
    if (!is.null(path) && nzchar(path)) paste0("Path: ", path)
  )
  
  extra_lines <- if (!is.null(msg_list) && length(msg_list) > 0L) {
    as.character(unlist(msg_list, use.names = FALSE))
  } else {
    character(0)
  }
  
  lines <- c(default_lines, extra_lines)
  lines <- lines[!is.na(lines) & nzchar(lines)]
  
  # Split any embedded newlines so box width stays aligned
  lines <- unlist(strsplit(lines, "\n", fixed = TRUE), use.names = FALSE)
  
  width <- max(nchar(lines, type = "width"), 0L)
  border <- paste(rep("#", width + 4L), collapse = "")
  body <- vapply(
    lines,
    function(line) {
      pad <- width - nchar(line, type = "width")
      paste0("# ", line, strrep(" ", max(pad, 0L)), " #")
    },
    character(1)
  )
  
  banner <- c(border, body, border)
  cat(paste(banner, collapse = "\n"), "\n", sep = "")
  invisible(banner)
}

#' Read Header Lines Between Start and End Delimiters
#'
#' Scans a text or data file line by line (after trimming leading and trailing
#' whitespace) for a starting delimiter line, collects subsequent trimmed lines
#' up to a closing delimiter line, and returns both the collected header lines
#' and the 1-based line number of the closing delimiter.
#'
#' @param fname Character scalar giving the file path to read (typically a
#'   header-prefixed data file such as an IMU recording file). Passed to
#'   [base::file()] with `open = "r"`.
#' @param start_string Character scalar specifying the exact trimmed line content
#'   that marks the start of the header block. Lines before and including
#'   `start_string` are not included in `header_content`.
#' @param end_string Character scalar specifying the exact trimmed line content
#'   that marks the end of the header block. `end_string` itself is excluded
#'   from `header_content`.
#' @param lmax Positive integer scalar giving the maximum number of line-read
#'   iterations to perform across the entire scan (both searching for
#'   `start_string` and reading through `end_string`). Defaults to `50`.
#'
#' @details
#' Each read line is trimmed with [base::trimws()] before comparison and
#' storage. The function closes the file connection before returning `NULL` when
#' `start_string` is not found within `lmax` iterations, and before throwing an
#' error via [base::stop()] when `start_string` is found but `end_string` is not
#' reached within `lmax` iterations.
#'
#' Note on connection cleanup and line counting:
#' * If an unexpected error occurs mid-loop (for example, hitting end-of-file
#'   before `lmax` lines are read), the connection opened with [base::file()]
#'   is not wrapped in an `on.exit()` handler in the current implementation.
#' * Because `ln` is incremented after each line read and before `lmax` is
#'   checked, `lmax` caps total read steps rather than guaranteeing `lmax`
#'   lines after `start_string`.
#'
#' @return A named list with two elements when both delimiters are found within
#'   `lmax` steps:
#'   \describe{
#'     \item{`header_content`}{Character vector (or `NULL` if `start_string` and
#'       `end_string` occur on consecutive lines) containing the trimmed lines
#'       strictly between `start_string` and `end_string`.}
#'     \item{`header_end_line`}{Numeric/integer value indicating the line counter
#'       position at which `end_string` was matched.}
#'   }
#'   Returns `NULL` (with a console message via [base::cat()]) if `start_string`
#'   is not found within `lmax` iterations. Stops with an error if `start_string`
#'   is found but `end_string` is not found within `lmax` iterations.
#'
#' @examples
#' tmp <- tempfile(fileext = ".txt")
#' writeLines(c(
#'   "# preamble",
#'   "--- BEGIN HEADER ---",
#'   "device: imu-01",
#'   "sample_rate_hz: 200",
#'   "--- END HEADER ---",
#'   "0.001, 0.0, 0.0, 9.81"
#' ), tmp)
#'
#' hdr <- generic_header_reader(
#'   fname = tmp,
#'   start_string = "--- BEGIN HEADER ---",
#'   end_string = "--- END HEADER ---",
#'   lmax = 20
#' )
#' hdr$header_content
#' hdr$header_end_line
#'
#' unlink(tmp)
#'
#' @seealso [base::readLines()], [base::trimws()], [utils::head()]
#' @export
generic_header_reader <- function(fname,start_string,end_string,lmax=50) {
  con=file(fname,'r')
  hc=c()  # header content
  rl=' '
  ln=1
  hsf=FALSE  # header start found
  hef=FALSE  # header end found
  while(rl!=start_string & ln<=lmax) {
    rl=trimws(readLines(con,n=1))
    if(rl==start_string) hsf=TRUE
    ln=ln+1
  }
  if(!hsf) {
    cat('Header start not found after reading',
        as.character(lmax),'lines.',sep=' ')
    close(con)
    return(NULL)
  }
  while(rl!=end_string & ln<=lmax) {
    rl=trimws(readLines(con,n=1))
    if(rl==end_string) hef=TRUE
    hc=c(hc,rl)
    ln=ln+1
  }
  if(!hef) stop(paste('Header end not found after reading',
                      as.character(lmax),'lines.',sep=' '))
  close(con)
  res=list('header_content'=head(hc,-1),'header_end_line'=ln-1)
  return(res)
}

#' Paste a Vector Into a Natural-Language List
#'
#' Collapses a character vector with \code{sep} between elements and
#' \code{sepend} before the last one, e.g. \code{"a, b & c"}.
#'
#' @param v Character vector.
#' @param sep Optional character scalar placed between elements (default: no
#'   separator).
#' @param sepend Optional character scalar placed before the last element
#'   (default: \code{sep}, or no separator).
#'
#' @return Character scalar, or \code{NULL} if \code{v} is empty.
#'
#' @examples
#' imuAnalysis:::dpaste(c("x", "y", "z"), ", ", " & ")
#'
#' @keywords internal
dpaste <- function(v,sep,sepend) {
  # v: vector of strings
  if (length(v)==1) return(v[1])
  else if (length(v)==0) return(NULL)
  else if (length(v)>1) {
    if(missing(sep) & missing(sepend)) return(paste(v,collapse=''))
    else if(!missing(sep) & missing(sepend)) return(paste(v,collapse=sep))
    else if(missing(sep) & !missing(sepend)) return(paste(paste(v[-length(v)],collapse=''),tail(v,1),sep=sepend))
    else if(!missing(sep) & !missing(sepend)) return(paste(paste(v[-length(v)],collapse=sep),tail(v,1),sep=sepend))
  }
}

#' Assign a Function's Default Arguments in the Global Environment
#'
#' Development helper: evaluates the default value of each formal argument of
#' \code{fun} and assigns it, under the argument's name, in
#' \code{.GlobalEnv}, so the function body can be run line by line. Arguments
#' without a usable default are skipped.
#'
#' @param fun A function.
#' @param keepfirst Logical (default = \code{TRUE}). If \code{TRUE}, keep only
#'   the first element of character-vector defaults (e.g. \code{match.arg()}
#'   choices) and of list defaults.
#'
#' @return Called for its side effect (assignments in \code{.GlobalEnv});
#'   returns \code{NULL} invisibly.
#'
#' @keywords internal
load_default_args <- function(fun,keepfirst=T) {
  y <- formals(fun)
  for(i in 1:length(y))  {
    x <- tryCatch(eval(y[[i]],envir=.GlobalEnv),  # To deal with missing args.
                  error=function(cond) return(NULL),
                  warning=function(cond) return(NULL))
    if(!is.null(x)) {
      if(keepfirst) {
        # Keep first element of vector of characters:
        if(is.character(x) & length(x)>1) x <- x[1]
        # Keep first element of list:
        if(is.list(x)) x <- x[[1]]
      }
      assign(names(y)[i],x,envir=.GlobalEnv)
    }
  }
}

#' Report a Problem by Stopping or Returning NULL From the Caller
#'
#' With \code{eh = "stop"}, raises an error with \code{msg}. With
#' \code{eh = "return"}, prints \code{msg} as a message and makes the
#' \emph{calling} function return \code{NULL}.
#'
#' @param msg Character scalar. Message to report.
#' @param eh Character: \code{"return"} or \code{"stop"}.
#'
#' @return Does not return normally: either signals an error or returns
#'   \code{NULL} from the calling function.
#'
#' @keywords internal
herr <- function(msg,eh=c('return','stop')) {
  if(eh=='stop') stop(msg)
  if(eh=='return') {
    # cat(msg,'\n',sep='')
    message(msg)
    do.call(return,list(NULL),envir=parent.frame())
  }
}

#' Find Contiguous Blocks in an Ascending Integer Vector
#'
#' Splits a strictly ascending integer vector into contiguous runs (blocks) of
#' consecutive integers differing by 1. Used by \code{compute_offsets()} to
#' group the sample indices that fall below the immobility threshold into
#' immobility periods. Base-R equivalent of \code{find_blocks()} in the Python
#' package \code{imu_analysis}.
#'
#' @param x An integer (or whole-number numeric) vector sorted in strictly
#'   ascending order, such as the output of \code{which()}.
#'
#' @return A named list with two elements:
#'   \describe{
#'     \item{nblocks}{Integer scalar giving the number of contiguous blocks
#'       (0 for an empty input).}
#'     \item{blocks}{Unnamed list of integer vectors, each containing one
#'       contiguous block.}
#'   }
#'
#' @examples
#' find_blocks(c(1L, 2L, 3L, 6L, 7L, 10L))
#' # $nblocks: 3; $blocks: 1:3, 6:7, 10
#'
#' @export
find_blocks <- function(x) {
  if (!is.numeric(x) || any(is.na(x)) || any(x != round(x))) {
    stop("`x` must be a vector of whole numbers without NA.", call. = FALSE)
  }
  x <- as.integer(x)
  if (length(x) == 0) return(list(nblocks = 0L, blocks = list()))
  if (any(diff(x) < 1L)) stop("`x` must be strictly ascending.", call. = FALSE)
  blocks <- unname(split(x, cumsum(c(1L, diff(x) != 1L))))
  list(nblocks = length(blocks), blocks = blocks)
}
