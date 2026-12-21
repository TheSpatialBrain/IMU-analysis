# IMU header ----

#' Parse IMU File Header
#'
#' Extracts and standardizes configuration metadata from an IMU text file header,
#' including sensor ranges, sampling frequencies, encoding bits, and filter settings.
#'
#' @details
#' Expects a header structure in the input file formatted as follows:
#' \preformatted{
#' HEADER START
#' date: 20210114 @ 17h28min
#' Sensor type: MPU9250
#' Sensor interface: USB
#' Sensor version: 01
#' Acc range: +- 4g
#' Gyr range: +- 1000deg/s
#' Mag range: +- 4800microT
#' Sampling frequency: 300Hz
#' Acc encoding: I16
#' Gyr encoding: I16
#' Mag encoding: I14
#' Acc filter: Acc @ 218.1Hz 1.88ms
#' Gyr filter: Gyro @ 250Hz 0.97ms
#' HEADER END
#' }
#'
#' @param fname A character string specifying the path to the IMU data file.
#' @return A list containing two elements:
#'   \itemize{
#'     \item \code{sensor_config}: A data frame of processed configuration items and extracted numeric values.
#'     \item \code{header_end_line}: The file line index where the header block terminates.
#'   }
#' @importFrom stringr str_match
#' @export
parse_imu_header <- function(fname) {
  
  header <- generic_header_reader(fname,'HEADER START','HEADER END')
  if(is.null(header)) return(NULL)
  
  ss <- strsplit(header$header_content,':')
  hd <- as.data.frame(t(sapply(strsplit(header$header_content,':'),trimws)),stringsAsFactors=F)
  colnames(hd) <- c('item','value')
  
  # Get date and convert to a POSIXct datetime object (preserving time)
  dt <- subset(hd,grepl('date',hd$item,ignore.case=T))
  dt$value <- trimws(dt$value)
  dt$unit <- "YYY_MM_DD-HH_MM_SS"
  
  # Get sensor type
  st <- subset(hd,grepl('type',hd$item,ignore.case=T))
  st$value <- trimws(st$value)
  st$unit <- "NA"
  
  # Get interface type
  it <- subset(hd,grepl('interface',hd$item,ignore.case=T))
  it$value <- trimws(it$value)
  it$unit <- "NA"
  
  # Get sensor version
  sv <- subset(hd,grepl('version',hd$item,ignore.case=T))
  sv$value <- trimws(sv$value)
  sv$unit <- "NA"
  
  # Get sensor ranges
  sr <- subset(hd,grepl('range',hd$item))
  sr_sm <- stringr::str_match(sr$value,'^[+][-]\\s(\\d+)\\s?(.*)$')
  sr$value <- as.numeric(sr_sm[,2])
  sr$unit <- sr_sm[,3]
  
  # Get sensor encoding
  se <- subset(hd,grepl('encoding',hd$item))
  se$unit <- se$value
  se$value <- 2^(as.numeric(stringr::str_match(se$value,'[0-9]+'))-1)
  
  # Get sampling frequency
  sf <- subset(hd,grepl('freq',hd$item))
  sf$value <- as.numeric(stringr::str_match(sf$value,'[0-9]+'))
  sf$unit <- "Hz"
  
  # Get gyroscope filter values
  fvg <- subset(hd,grepl('gyro filter',hd$item,ignore.case=T))
  fvg_sm <- stringr::str_match(fvg$value,"^(\\d+\\.?\\d+?)Hz\\s(\\d+\\.?\\d+)ms$")
  gfc <- data.frame(item="Gyro filter cutoff",value=fvg_sm[,2])  # Gyro filter cutoff frequency
  gfc$unit <- "Hz"
  gfl <- data.frame(item="Gyro filter latency",value=fvg_sm[,3])  # Gyro filter group delay/latency
  gfl$unit <- "ms"
  
  # Get accelerometer filter values
  fva <- subset(hd,grepl('acc filter',hd$item,ignore.case=T))
  fva_sm <- stringr::str_match(fva$value,"^(\\d+\\.?\\d+?)Hz\\s(\\d+\\.?\\d+)ms$")
  afc <- data.frame(item="Acc filter cutoff",value=fva_sm[,2])  # Gyro filter cutoff frequency
  afc$unit <- "Hz"
  afl <- data.frame(item="Acc filter latency",value=fva_sm[,3])  # Gyro filter group delay/latency
  afl$unit <- "ms"
  
  # Build final dataframe
  header_info <- rbind(dt,st,it,sv,sr,se,gfc,gfl,afc,afl,sf); row.names(header_info)=c()
  res <- list('sensor_config'=header_info,
              'header_end_line'=header$header_end_line)
  
  return(res)
  
}

# Axes inversion ----

#' Rotate 3D Row Vectors Counter-Clockwise About the Z-Axis
#'
#' Applies a right-handed (counter-clockwise when looking down the positive
#' z-axis toward the origin) rotation by `angle` radians around the z-axis to a
#' matrix or data frame of 3D vectors stored as rows.
#'
#' @param m Numeric matrix with 3 columns (or a data frame coercible via
#'   [base::as.matrix()]), where each row represents a 3D vector \eqn{(x, y, z)}.
#' @param angle Numeric scalar giving the rotation angle in **radians** (positive
#'   values rotate counter-clockwise in the xy-plane).
#'
#' @details
#' For a column vector \eqn{v \in \mathbb{R}^3}, the counter-clockwise z-axis
#' rotation matrix is:
#' \deqn{R_z(\theta) = \begin{pmatrix}
#'   \cos\theta & -\sin\theta & 0 \\
#'   \sin\theta &  \cos\theta & 0 \\
#'   0          &  0          & 1
#' \end{pmatrix}}
#' Because `m` stores vectors as rows (\eqn{v^\top}), post-multiplying `m` by
#' `t(rmat)` computes \eqn{v^\top R_z(\theta)^\top} for every row simultaneously,
#' keeping `z` unchanged and transforming `(x, y)` to
#' `(x cos(angle) - y sin(angle), x sin(angle) + y cos(angle))`. Original column
#' names are preserved on the returned matrix.
#'
#' @return A numeric matrix of the same dimensions as `m` (`n x 3`) containing
#'   the rotated 3D row vectors, with original column names preserved.
#'
#' @examples
#' # Rotate a unit vector along +x by pi/2 radians (90 deg CCW) -> (0, 1, 0)
#' v <- matrix(c(1, 0, 0), nrow = 1, dimnames = list(NULL, c("x", "y", "z")))
#' rotate_V_CCW_about_z(v, pi / 2)
#'
#' # Rotate multiple row vectors at once
#' pts <- rbind(
#'   c(1, 0, 0),
#'   c(0, 1, 0),
#'   c(1, 1, 2)
#' )
#' colnames(pts) <- c("ax", "ay", "az")
#' rotate_V_CCW_about_z(pts, angle = pi / 4)
#'
#' @seealso [base::as.matrix()], [base::cos()], [base::sin()]
#' @export
rotate_V_CCW_about_z <- function(m, angle) {
  cnames <- colnames(m)
  if(is.data.frame(m)) m <- as.matrix(m)
  rmat <- matrix(
    c(cos(angle), -sin(angle), 0,
      sin(angle),  cos(angle), 0,
      0,           0,          1), 
    nrow = 3, byrow = TRUE
  )
  rotated_m <- m %*% t(rmat)
  colnames(rotated_m) <- cnames
  return(rotated_m)
}

#' Remap and Invert 3D Sensor Axes into a Target Reference Frame
#'
#' Re-expresses a matrix or data frame of 3D vector observations (such as
#' tri-axial accelerometer or gyroscope channels) into a target right-handed
#' reference frame using a 3x3 axis-remapping and sign-inversion matrix
#' (`invmat`).
#'
#' @param M Numeric matrix with 3 columns (for example, `ax`, `ay`, `az` or
#'   `gx`, `gy`, `gz`), or a data frame coercible to a numeric matrix via
#'   [base::as.matrix()], where each row is a 3D observation.
#' @param invmat A 3x3 numeric matrix specifying how each output channel `i`
#'   (`i = 1, 2, 3`) is formed by scaling and summing the input columns of `M`.
#'   Typically a signed permutation matrix (entries in `{-1, 0, 1}`) that
#'   reorders axes and applies sign flips to establish a right-handed frame.
#'
#' @details
#' For each output index `i` in `1:3`, the function forms a diagonal weight
#' matrix from row `i` of `invmat` (`diag(invmat[i, ])`), post-multiplies `M`
#' to scale each input column by the corresponding entry of `invmat[i, ]`, and
#' takes row sums (`rowSums(...)`) to produce column `i` of the result:
#' \deqn{S_{:, i} = \sum_{j=1}^{3} \text{invmat}_{i, j} \, M_{:, j}}
#' Equivalent to `M %*% t(invmat)` for a 3x3 `invmat`, this supports both
#' axis permutations (e.g., swapping `x` and `y`) and sign inversions (e.g.,
#' flipping axis polarity) while preserving column names from `M`.
#'
#' **Note on input type preservation:** In the current implementation,
#' `is.data.frame(M)` is checked again after `M <- as.matrix(M)`, so that
#' second check evaluates to `FALSE` and `S` is returned as a numeric matrix
#' even when `M` starts as a data frame.
#'
#' @return A 3-column numeric matrix with the same number of rows as `M` and
#'   column names copied from `colnames(M)`.
#'
#' @examples
#' # Example: Swap X and Y and invert Z (e.g., sensor-to-head right-handed frame)
#' imu <- data.frame(
#'   ax = c(0.1, -0.2),
#'   ay = c(1.0,  2.0),
#'   az = c(9.8,  9.7)
#' )
#' inv_mat <- matrix(c(
#'   0,  1,  0,
#'   1,  0,  0,
#'   0,  0, -1
#' ), nrow = 3, byrow = TRUE)
#'
#' apply_invmatrix(imu, inv_mat)
#'
#' @seealso [base::as.matrix()], [base::diag()], [base::rowSums()], [base::sapply()]
#' @export
apply_invmatrix <- function(M,invmat) {
  if(is.data.frame(M)) M=as.matrix(M)
  S=sapply(1:3,function(i) rowSums((M%*%diag(invmat[i,]))))
  colnames(S)=colnames(M)
  if(is.data.frame(M)) S=as.data.frame(S)
  return(S)
}

# Load IMU data ----

#' Load, Preprocess, and Transform MPTek IMU Data
#'
#' Ingests raw Inertial Measurement Unit (IMU) ASCII data acquired via MPTek
#' software, parses optional header metadata, checks frame-counter continuity
#' with gap interpolation, scales accelerometer and gyroscope channels to physical
#' units, converts temperature to degrees Celsius, and optionally remaps
#' sensor axes into a head-centered reference frame.
#'
#' @param fname Character string. Full file path to the raw IMU ASCII data file.
#' @param ra Numeric. Full-scale accelerometer measurement range (\eqn{\pm g}).
#'   Default = \code{2}. If omitted and a valid header is detected in
#'   \code{fname}, the range is read from the header configuration. An
#'   explicitly provided value overrides header metadata.
#' @param rg Numeric. Full-scale gyroscope measurement range
#'   (\eqn{\pm \text{deg/s}}). Default = \code{1000}. Same precedence and
#'   fallback handling as \code{ra}.
#' @param sf Numeric. Sampling frequency (Hz). Default = \code{300}. Same
#'   precedence and fallback handling as \code{ra}.
#' @param remap Logical. If \code{TRUE} (default), applies a \eqn{+\pi/4}
#'   (\eqn{+45^\circ}) counter-clockwise rotation about the Z-axis followed by a
#'   transformation matrix (\code{invmat}) mapping sensor axes to the head
#'   anatomical reference frame (\eqn{+x}: anterior/nose, \eqn{+y}:
#'   lateral/left ear, \eqn{+z}: dorsal/upward).
#' @param verbose Logical. If \code{TRUE} (default), prints execution milestones,
#'   data integrity alerts, and diagnostic baseline statistics to the console.
#' @param offsets Optional output of \code{compute_offsets()} for this IMU. If
#'   given, the offsets (and stretch factors) are subtracted with
#'   \code{subtract_offsets()} after scaling and before the reference frame
#'   alignment, i.e. in the sensor's own axes, in which \code{compute_offsets()}
#'   computes them. Default \code{NULL}: no correction.
#'
#' @details
#' \subsection{Sequential Execution Pipeline}{
#' The processing pipeline runs through 9 stages:
#' \enumerate{
#'   \item \bold{Parameter Initialization:} Checks file existence, records
#'         whether \code{ra}, \code{rg}, or \code{sf} were explicitly supplied,
#'         and defines axis-alignment matrices (\code{mag2ag}, \code{invmat}).
#'   \item \bold{IMU Header Parsing:} Calls \code{parse_imu_header()} to read
#'         header metadata when present and warns if no header is found.
#'   \item \bold{Raw Data Importation:} Reads tabular ASCII data via
#'         \code{read.table()}, skipping \code{header$header_end_line} rows
#'         when a header is present.
#'   \item \bold{Frame Loss Detection & Gap Interpolation:} Inspects frame
#'         counter steps (\code{diff(data$V1)}). If gaps are found, inserts
#'         missing frame indices, linearly interpolates \code{V2:V11} via
#'         \code{stats::approx()}, and applies zero-order hold across
#'         \code{V12:V19}.
#'   \item \bold{Channel Subsetting:} Extracts columns \code{2:8} and appends a
#'         zero-filled synchronization column, dropping the frame counter.
#'   \item \bold{Physical Unit Scaling:} Reads accelerometer/gyroscope ranges and
#'         bit encodings (\code{Acc encoding}, \code{Gyr encoding}; defaulting to
#'         \eqn{2^{15}}) and sampling frequency from the header when not
#'         overridden, then scales channels to \eqn{g} and \eqn{\text{deg/s}}
#'         and names the 8 columns \code{ax, ay, az, gx, gy, gz, temp, sync}.
#'   \item \bold{Diagnostic Logging & Unit Conversions:} Prints the median total
#'         acceleration norm and gyroscope baseline standard deviations, converts
#'         \code{temp} to degrees Celsius (\eqn{T = \text{ADC} / 333.87 + 21}),
#'         and coerces \code{sync} to integer.
#'   \item \bold{Offset Correction (\code{offsets}):} When \code{offsets} is
#'         given, subtracts them with \code{subtract_offsets()}, in the
#'         sensor's own axes.
#'   \item \bold{Reference Frame Alignment (\code{remap}):} When
#'         \code{remap = TRUE}, rotates accelerometer and gyroscope vectors
#'         \eqn{+\pi/4} rad CCW around Z via \code{rotate_V_CCW_about_z()} and
#'         applies \code{invmat} via \code{apply_invmatrix()}.
#'   \item \bold{Final Formatting & Time Series Output:} Returns a
#'         \code{\link[stats]{ts}} object starting at \eqn{t = 0} with
#'         \code{frequency = sf}.
#' }
#' }
#'
#' @return An invisible multivariate time-series object
#'   (\code{\link[stats]{ts}}) sampled at \code{sf} Hz starting at \eqn{t = 0},
#'   with columns:
#' \describe{
#'   \item{\code{ax, ay, az}}{Measured linear acceleration (\eqn{g}), in the
#'     head reference frame if \code{remap = TRUE}.}
#'   \item{\code{gx, gy, gz}}{Angular velocity (\eqn{\text{deg/s}}), in the head
#'     reference frame if \code{remap = TRUE}.}
#'   \item{\code{temp}}{Internal sensor temperature (\eqn{^\circ\text{C}}).}
#'   \item{\code{sync}}{Integer synchronization channel.}
#' }
#'
#' @note
#' Depends on helper functions \code{parse_imu_header()}, \code{herr()},
#' \code{dpaste()}, \code{rotate_V_CCW_about_z()}, and
#' \code{apply_invmatrix()}. Note that the commented-out sync-column reordering
#' in Section 9 leaves \code{sync} in its eighth column position.
#'
#' @seealso \code{\link[stats]{ts}}, \code{\link[stats]{approx}}
#'
#' @examples
#' \dontrun{
#' imu_data <- load_imu(
#'   fname   = "path/to/imu_data.txt",
#'   ra      = 2,
#'   rg      = 1000,
#'   sf      = 300,
#'   remap   = TRUE,
#'   verbose = TRUE
#' )
#'
#' str(imu_data)
#' plot(imu_data[, c("ax", "ay", "az")], plot.type = "single")
#' }
#'
#' @export
load_imu <- function(fname,
                     ra=2,rg=1000,sf=300,
                     remap=TRUE,
                     verbose=TRUE,
                     offsets=NULL) {
  
  # -------------------------------------------------------------------------- #
  # 1. Parameter Initialization ----
  # -------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Parameter Initialization ===\n")
  
  # Determine if sensor configuration parameters were explicitly specified by caller
  missing_ra <- missing(ra)
  missing_rg <- missing(rg)
  missing_sf <- missing(sf)
  
  if(!missing_ra) message('Forcing accelerometer range to +-',ra,' g.')
  if(!missing_rg) message('Forcing gyroscope range to +-',rg,' deg/s.')
  if(!missing_sf) message('Forcing sampling frequency to ',sf,' Hz.')
  
  if(!file.exists(fname)) herr(paste0(basename(fname),' not found.'),'return')
  
  # Grouping aliases for 3-axis sensor channel selection
  a <- c('ax','ay','az')  # Raw acceleration
  g <- c('gx','gy','gz')  # Gyroscopes
  m <- c('mx','my','mz')  # Magnetometers
  
  # Transformation matrix to align magnetometer axes with acc/gyr reference frame
  mag2ag <- matrix(c(0,  1,  0,
                     1,  0,  0,
                     0,  0, -1),nrow=3,byrow=3)
  
  # Transformation matrix mapping mapping sensor frame to head anatomical frame:
  # +x: anterior/nose, +y: lateral/left ear, +z: dorsal/upward
  # See https://github.com/teamnbc/HomingTask/tree/main/Analysis/RHoming/imu#sensor-orientation
  invmat <- matrix(c(1,  0,  0,
                     0, -1,  0,
                     0,  0, -1),nrow=3,byrow=3)
  
  # -------------------------------------------------------------------------- #
  # 2. IMU Header Parsing ----
  # -------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== IMU Heading Parsing ===\n")
  
  header <- parse_imu_header(fname)
  if(is.null(header)) {
    warning('Could not find/read a header for file: ',basename(fname),call. = FALSE)
    if(any(c(!missing_ra,!missing_rg,!missing_sf))) {
      cat('Will use value(s) provided as args.\n')
    } else{
      cat('Will use default values.\n')
    }
    cat('Worth checking if this is correct!\n')
  } else {
    cfg <- header$sensor_config
  }
  
  # ------------------------------------------------------------------------- #
  # 3. Raw Data Importation ----
  # ------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Raw Data Importation ===\n")
  
  # Skip header metadata lines if present; otherwise parse entire file
  if(!is.null(header))
    data <- read.table(fname,header=F,skip=header$header_end_line,stringsAsFactors=F)
  else
    data <- read.table(fname,header=F,stringsAsFactors=F)
  
  # ------------------------------------------------------------------------- #
  # 4. Frame Loss Detection & Gap Interpolation ----
  # ------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Data Integrity Check ===\n")

  # Check frame counter column (V1) for missing data packets
  dfc <- diff(data$V1)
  udfc <- unique(dfc)
  
  if(length(udfc)>1) {
    nlost <- sum(dfc-1)
    nframes <- nrow(data)
    warning("Gaps detected in frame counter. Unreceived sample step sizes: ", 
            dpaste(udfc[!udfc == 1], ", ", " & "), " frames.\n",
            "Missed ", nlost, "/", nframes, " frames (", round(100 * nlost / nframes, 3), "% loss).",
            call. = FALSE)
    cat("Interpolating missing frames.\n")
    
    # Generate complete, gapless counter sequence
    ints <- seq(from=data$V1[1],to=data$V1[nrow(data)],by=1)
    mcv <- ints[which(!ints%in%data$V1)]  # Missing frame counter values
    
    # Allocate empty data frame rows for missing frame positions
    df <- as.data.frame(matrix(NA_integer_,
                               nrow = length(mcv),
                               ncol = ncol(data),
                               dimnames = list(NULL, colnames(data))))
    df$V1 <- mcv
    
    # Re-insert missing frames and re-sort temporally by counter value
    combined_df <- rbind.data.frame(data,df)
    data <- combined_df[order(combined_df$V1), ]
    row.names(data) <- seq(1,nrow(data))
    
    # Linearly interpolate sensor columns (Acc/Gyr/Temp) across missing frames
    w <- which(data$V1%in%mcv)  # Indices of rows corresponding to missing counter values
    for(col in paste("V",2:11,sep="")) {
      data[[col]][w] <- stats::approx(
        x = data$V1,
        y = data[[col]],
        xout = mcv,
        rule = 2
      )$y
    }
    
    # Zero-order hold (sample and hold) for non-interpolated digital/sync columns
    non_itp_cols <- paste("V",12:19,sep="")
    for(i in w) data[i,non_itp_cols] <- data[i-1,non_itp_cols]
  }
  
  # ------------------------------------------------------------------------- #
  # 5. Channel Subsetting ----
  # ------------------------------------------------------------------------- #
  
  if(verbose) {
    cat("\n=== Channel Subsetting ===\n")
    cat("Extracting Acc/Gyr/Temp channels and dropping frame counter.\n")
  }
  
  # Extract Acc/Gyr/Temp/sync channels and drop frame counter
  data <- cbind(data[,c(2:8)])
  
  # ------------------------------------------------------------------------- #
  # 6. Physical Unit Scaling (LSB -> Real Units) ----
  # ------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Physical Unit Scaling ===\n")
  
  if(!is.null(header)) {
    if(missing_ra) ra <- as.integer(cfg[cfg$item=='Acc range','value'])  # Acc full-scale range (e.g. 2 for +/- 2g)
    if(missing_rg) rg <- as.integer(cfg[cfg$item=='Gyr range','value'])  # Gyr full-scale range (e.g. 250 for +- 250deg/s)
    ae <- as.integer(cfg[cfg$item=='Acc encoding','value'])  # Acc resolution (2^15 for INT16)
    ge <- as.integer(cfg[cfg$item=='Gyr encoding','value'])  # Gyr resolution (2^15 for INT16)
    # me <- as.integer(cfg[cfg$item=='Mag encoding','value'])  # Mag encoding (2^13 for I14).
    
    if(missing_sf) {
      gi <- which(grepl('^.*freq.*$',cfg$item))
      if(length(gi)==0) herr('Acquisition frequency missing from header.','return')
      sf <- as.integer(cfg[gi,'value'])
    }
  } else {
    # Default full-scale bit depth assuming standard signed 16-bit integer output
    ae <- 2^15
    ge <- 2^15
  }
  
  cat("Accelerometer full scale: \u00b1", ra, " g\n", sep = "")
  cat("Gyroscope full scale:     \u00b1", rg, " deg/s\n", sep = "")
  cat("Sampling frequency:       ", sf, " Hz\n", sep = "")
  
  # Convert raw integers to physical units via full-scale diagonal scaling matrix
  data <- as.data.frame(as.matrix(data)%*%diag(c(rep(c(ra/ae,rg/ge,1),c(3,3,1)))))
  colnames(data) <- c(a,g,'temp')
  
  # -------------------------------------------------------------------------- #
  # 7. Diagnostic Logging & Unit Conversions ----
  # -------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Diagnostic Logging & Unit Conversions ===\n")
  
  cat('Median total acceleration vector norm: ', round(median(sqrt(rowSums(data[, a]^2))), 2), ' g\n', sep = '')
  cat('Gyroscope baseline SD (X, Y, Z):      ', dpaste(round(apply(data[, g], 2, sd), 2), ", ", " & "), ' deg/s\n', sep = '')
  
  # Convert raw thermistor ADC output to degrees Celsius per datasheet specifications
  # Formula: T (deg C) = (Raw_Temp / Sensitivity) + Room_Temp_Offset
  data$temp <- data$temp / 333.87 + 21
  
  # -------------------------------------------------------------------------- #
  # 8. Offset Correction & Reference Frame Alignment (Optional) ----
  # -------------------------------------------------------------------------- #
  
  # Offsets are computed in the sensor's own axes: subtract them before remapping
  if(!is.null(offsets)) {
    if(verbose) cat("\n=== Offset Correction ===\n")
    data <- subtract_offsets(data, offsets, col_acc = a, col_gyr = g)
  }

  if(remap) {
    if(verbose) cat("\n=== Reference Frame Alignment ===\n")
    
    # Step 1: Rotate sensor frame pi/4 (45 deg) CCW about Z-axis
    # See https://github.com/teamnbc/HomingTask/tree/main/Analysis/RHoming/imu#sensor-orientation
    data <- cbind.data.frame(
      rotate_V_CCW_about_z(data[,a],pi/4),
      rotate_V_CCW_about_z(data[,g],pi/4),
      # rotate_V_CCW_about_z(data[,m],pi/4),
      data["temp"]
    )

    # Step 2: Apply transformation matrix to map sensor values into head reference frame
    data <- cbind.data.frame(
      apply_invmatrix(data[,a],invmat),
      apply_invmatrix(data[,g],invmat),
      # apply_invmatrix(data[,m],invmat),
      data["temp"]
    )
  }
  
  # -------------------------------------------------------------------------- #
  # 9. Final Formatting & Time Series Output ----
  # -------------------------------------------------------------------------- #
  
  if(verbose) cat("\n=== Final Formatting ===\n")
  
  # Return populated multivariate time-series object starting at t = 0
  invisible(ts(data=data,frequency=sf,start=0))
}

# Plotting functions ----

#' Interactive Dygraph Plot of IMU Data
#'
#' This function creates an interactive two-panel time series plot of raw IMU
#' acceleration and gyroscope data using the \pkg{dygraphs} package.
#' The upper panel shows raw 3-axis accelerations (\code{ax}, \code{ay},
#' \code{az}), while the lower panel shows angular velocities (\code{gx},
#' \code{gy}, \code{gz}). The plot is interactive: users can zoom, pan, and
#' select ranges dynamically in a web browser or viewer pane.
#'
#' @param data A time-series object or \code{zoo/xts}-like data frame containing
#'   IMU channels and a \code{time()} index. Expected column names include:
#'   \itemize{
#'     \item Raw acceleration: \code{ax}, \code{ay}, \code{az}
#'     \item Gyroscope: \code{gx}, \code{gy}, \code{gz}
#'   }
#'   Typically produced by \code{\link{load_imu}}.
#' @param xcol Color specification for the X-axis channel (\code{ax}, \code{gx}).
#'   Defaults to \code{"#ff7f0e"}.
#' @param ycol Color specification for the Y-axis channel (\code{ay}, \code{gy}).
#'   Defaults to \code{"#2ca02c"}.
#' @param zcol Color specification for the Z-axis channel (\code{az}, \code{gz}).
#'   Defaults to \code{"#1f77b4"}.
#' @param title Optional character string. Title displayed above the acceleration
#'   panel. If \code{NULL}, no title is shown.
#'
#' @details
#' The function relies on \pkg{dygraphs} to render synchronized two-panel
#' plots (\code{group = "imudata"}):
#' \itemize{
#'   \item \strong{Acceleration panel}: raw accelerations (\code{ax}, \code{ay},
#'         \code{az}) plotted in \code{g} with symmetric limits scaled to
#'         \code{1.05} times the maximum absolute value.
#'   \item \strong{Gyroscope panel}: angular velocity components (\code{gx},
#'         \code{gy}, \code{gz}) plotted in \code{deg/s} with symmetric limits
#'         scaled to \code{1.05} times the maximum absolute value and a bottom
#'         range selector.
#' }
#'
#' Panel dimensions are scaled from the current graphics device size in pixels
#' (\code{grDevices::dev.size("px")}). When present, the custom stylesheet
#' \code{inst/css/legend.css} (resolved via \code{system.file()} with a
#' source-tree fallback) is applied to the acceleration dygraph.
#'
#' @return A browsable \code{htmltools::tagList} containing the two
#'   \code{dygraphs} widgets, rendered in an interactive viewer or browser.
#'
#' @note
#' Axis colors are now passed explicitly via \code{xcol}, \code{ycol}, and
#' \code{zcol} rather than read from global variables, and the stylesheet is
#' resolved from the installed package rather than a \code{ppath} global.
#'
#' @seealso
#' \code{\link{load_imu}}, \pkg{dygraphs}, \pkg{htmltools}
#'
#' @examples
#' \dontrun{
#' imu_file <- "~/path/to/imu_data.txt"
#' imu_data <- load_imu(imu_file)
#'
#' # Interactive plot with default axis colors
#' plot_imu_dg(imu_data, title = "IMU Trial")
#'
#' # Custom axis colors
#' plot_imu_dg(imu_data, xcol = "#d62728", ycol = "#2ca02c", zcol = "#1f77b4")
#' }
#'
#' @export
plot_imu_dg <- function(data,
                        xcol="#ff7f0e",
                        ycol="#2ca02c",
                        zcol="#1f77b4",
                        title=NULL) {
  
  cols <- c(xcol,ycol,zcol)
  
  # Character vectors to simplify data handling
  a <- c('ax','ay','az')
  g <- c('gx','gy','gz')
  
  # Ranges
  a_max <- 1.05*max(abs(range(data[,a])))
  g_max <- 1.05*max(abs(range(data[,g])))
  
  # Get current viewer tab width and height
  current_size <- grDevices::dev.size("px")
  wdth <- current_size[1]
  hght <- current_size[2]
  
  # css file for dygraph rendering
  cssfile <- system.file("css", "legend.css", package = "imuAnalysis")
  if (!nzchar(cssfile) && file.exists(file.path("inst", "css", "legend.css"))) {
    cssfile <- file.path("inst", "css", "legend.css")
  }
  
  # Data frame for acceleration data
  acc_df <- cbind.data.frame('time'=time(data),data[,a])
  
  # dygraph object for acceleration
  acc_graph <- dygraphs::dygraph(
    acc_df,
    width = wdth - 15,
    height = hght / 2 - 30,
    group = "imudata",
    main = if (is.null(title)) "" else title
  ) |>
    dygraphs::dyOptions(strokeWidth = 1, colors = cols, drawXAxis = FALSE) |>
    dygraphs::dyAxis("x", drawGrid = FALSE) |>
    dygraphs::dyAxis("y", drawGrid = TRUE, valueRange = c(-a_max, a_max), label = "Acceleration (g)")
  
  if (nzchar(cssfile)) {
    acc_graph <- dygraphs::dyCSS(acc_graph, css = cssfile)
  }
  
  # Data frame for gyroscopes
  gyr_df <- cbind.data.frame('time'=time(data),data[,c(g)])
  
  # dygraph object for gyroscopes
  gyr_graph <- dygraphs::dygraph(
    gyr_df,
    width = wdth - 15,
    height = hght / 2 - 30,
    group = "imudata"
  ) |>
    dygraphs::dyOptions(strokeWidth = 1, colors = cols, drawXAxis = FALSE) |>
    dygraphs::dyAxis("x", drawGrid = TRUE, label = "Time (s)") |>
    dygraphs::dyAxis("y", drawGrid = TRUE, valueRange = c(-g_max, g_max), label = "Angular velocity (deg/s)") |>
    dygraphs::dyRangeSelector(height = 25, strokeColor = "teal")
  
  # dygraph plot
  htmltools::browsable(htmltools::tagList(list(acc_graph,gyr_graph)))
  
}