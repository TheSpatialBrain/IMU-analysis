#' Synchronize Package Metadata, Rcpp Attributes, Documentation, and Build
#'
#' Updates `DESCRIPTION` dependencies from source usage, ensures `Rcpp` is
#' registered under both `LinkingTo` and `Imports`, regenerates `Rcpp` exports
#' and `roxygen2` documentation, reinstalls the package from the local source
#' tree, and optionally snapshots the `renv` lockfile when `DESCRIPTION`
#' changes.
#'
#' @param snapshot Logical scalar. If `TRUE` and `DESCRIPTION` changed during
#'   synchronization, calls [renv::snapshot()] to record the updated
#'   environment. Defaults to `FALSE`.
#'
#' @return Invisibly returns `NULL` after running the synchronization and
#'   installation steps.
#'
#' @details
#' Intended for interactive maintainer workflows in the package root
#' (`analysis/R`), not for runtime calls inside package functions. Note that
#' `attachment::att_amend_desc()`, `desc::desc_set_dep()`, `Rcpp::compileAttributes()`,
#' `devtools::document()`, and `renv::snapshot()` are called via `::` rather
#' than declared in `Imports` so runtime package installation stays lean.
#'
#' @examples
#' \dontrun{
#' sync_project()
#' sync_project(snapshot = TRUE)
#' }
#'
#' @export
sync_project <- function(snapshot = FALSE) {
  before_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  attachment::att_amend_desc()
  desc::desc_set_dep("Rcpp", type = "LinkingTo", file = ".")
  desc::desc_set_dep("Rcpp", type = "Imports", file = ".")
  after_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  
  Rcpp::compileAttributes()
  devtools::document()
  devtools::install(build = FALSE, upgrade = FALSE)
  
  if (snapshot && !identical(before_desc, after_desc)) {
    renv::snapshot()
  }
}

#' Synchronize Package Metadata, Rcpp Attributes, Documentation, and Build
#'
#' Updates `DESCRIPTION` dependencies from source usage while keeping
#' maintainer/workflow packages out of `Imports`, preserving optional packages
#' such as `rgl` in `Suggests`, ensuring `Rcpp` is registered under both
#' `LinkingTo` and `Imports`, regenerating `Rcpp` exports and `roxygen2`
#' documentation, unloading any active `imuCalibration` namespace before
#' reinstalling from the local source tree without `pak` dependency checks,
#' and optionally snapshotting an explicit `renv` lockfile when `DESCRIPTION`
#' changes.
#'
#' @param snapshot Logical scalar. If `TRUE` and `DESCRIPTION` changed during
#'   synchronization, calls [renv::snapshot()] with `type = "explicit"` and
#'   `prompt = FALSE` to record the updated environment. Defaults to `FALSE`.
#'
#' @return Invisibly returns `NULL` after running the synchronization and
#'   installation steps.
#'
#' @details
#' Intended for interactive maintainer workflows in the package root
#' (`analysis/R`), not for runtime calls inside package functions. Maintainer
#' helpers (`attachment`, `desc`, `devtools`, `renv`) are ignored during
#' `attachment::att_amend_desc()` and removed from `Imports` so runtime
#' installation on fresh machines stays lean, while `rgl` is kept in
#' `Suggests`. `devtools::install()` is called with `dependencies = FALSE` to
#' avoid `pak` system-package prompts during local rebuilds.
#'
#' @seealso [attachment::att_amend_desc()], [Rcpp::compileAttributes()],
#'   [devtools::document()], [devtools::install()], [renv::snapshot()]
#'
#' @examples
#' \dontrun{
#' sync_project()
#' sync_project(snapshot = TRUE)
#' }
#'
#' @export
sync_project_new <- function(snapshot = FALSE) {
  dev_pkgs <- c("attachment", "desc", "devtools", "renv")
  optional_pkgs <- c("rgl")
  
  before_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  
  attachment::att_amend_desc(
    pkg_ignore = dev_pkgs,
    extra.suggests = optional_pkgs,
    update.config = TRUE
  )
  
  # Ensure dev/optional packages are not left in Imports if previously added
  d <- desc::description$new("DESCRIPTION")
  for (pkg in c(dev_pkgs, optional_pkgs)) {
    d$del_dep(pkg, type = "Imports")
  }
  d$set_dep("Rcpp", type = "LinkingTo")
  d$set_dep("Rcpp", type = "Imports")
  for (pkg in optional_pkgs) {
    d$set_dep(pkg, type = "Suggests")
  }
  d$write("DESCRIPTION")
  
  after_desc <- paste(readLines("DESCRIPTION", warn = FALSE), collapse = "\n")
  
  Rcpp::compileAttributes()
  devtools::document()
  
  if ("package:imuCalibration" %in% search()) {
    try(detach("package:imuCalibration", unload = TRUE, character.only = TRUE), silent = TRUE)
  }
  if (isNamespaceLoaded("imuCalibration")) {
    try(unloadNamespace("imuCalibration"), silent = TRUE)
  }
  
  devtools::install(build = FALSE, upgrade = FALSE, dependencies = FALSE)
  
  if (snapshot && !identical(before_desc, after_desc)) {
    renv::snapshot(type = "explicit", prompt = FALSE)
  }
  
  invisible(NULL)
}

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
    "Project name: IMU-calibration",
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