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

# Load args with default values in function declaration.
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