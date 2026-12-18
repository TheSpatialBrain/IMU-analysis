#include <Rcpp.h>
#include <Rmath.h>
#include <algorithm>
#include <iostream>
#include <string>
using namespace Rcpp;

//--------------------------------------//
// Utilities.cpp                        //
// v0.4, Guillaume Dugué, Dec 18 2026.  //
//--------------------------------------//

//' Find Contiguous Blocks in an Ascending Integer Vector
//'
//' Splits a strictly ascending integer vector into contiguous runs (blocks) of
//' consecutive integers differing by 1.
//'
//' @param x An integer vector sorted in strictly ascending order (no duplicates
//'   or decreases).
//'
//' @return A named list with two elements:
//'   \describe{
//'     \item{nblocks}{Integer scalar giving the number of contiguous blocks.}
//'     \item{blocks}{List of integer vectors, each containing one contiguous
//'       block.}
//'   }
//'
//' @details
//' Throws an error via `Rcpp::stop()` if any adjacent pair satisfies
//' `x[i + 1] - x[i] < 1`. Input vectors of length 0 are not guarded against
//' underflow in the current C++ loop (`x.size() - 1`).
//'
//' @examples
//' \dontrun{
//' findblocksCpp(c(1L, 2L, 3L, 6L, 7L))
//' }
//'
//' @export
// [[Rcpp::export]]
List findblocksCpp(IntegerVector x)
{
  int i,j;
  // find blocks of contiguous integer values
  // e.g. if x=c(1,2,3,6,7), output will be list(c(1,2,3),c(6,7))
  for(i=0; i<x.size()-1; i++)
    if((x[i+1]-x[i])<1)
      stop("Error: values not in ascending order!");
  IntegerVector f(1),l(0); List L(0);
  for(i=0; i<x.size()-1; i++) {
    if(x[i+1]>x[i]+1) {
      f.push_back(i+1);
      l.push_back(i);
      IntegerVector y(l[l.size()-1]-f[f.size()-2]+1);
      for(j=0; j<y.size(); j++)
         y[j]=x[f[f.size()-2]+j];
      L.push_back(y);
    }
  }
  IntegerVector y(x.size()-f[f.size()-1]);
  for(j=0; j<y.size(); j++)
    y[j]=x[f[f.size()-1]+j];
  L.push_back(y);
  List lout = List::create(Named("nblocks") = L.size(), _["blocks"] = L);
  return lout;
}


// [[Rcpp::export]]
NumericVector convolveCpp(NumericVector a, NumericVector b)
{
  // Equivalent to convc(a,b) found in ~/Src/R/analysis.R and Cconvolve found in ~/Src/R/Ccode/Cconvolve.c
  // convolveCpp is a standalone function
  int i,j;
  int na=a.size();
  int nb=b.size();
  int nab=na+nb-1;
  NumericVector ab(nab);
  for(i=0; i<nab; i++)
    ab[i] = 0.0;
  for(i=0; i<na; i++)
    for(j=0; j<nb; j++)
      ab[i+j]+=a[i]*b[j];
  return(ab);
}


// [[Rcpp::export]]
List recurtimeCpp(NumericVector spike1, NumericVector spike2)
{
  // recurback1 and recurfor1 are vectors of same size as spike1
  // spike1 contains the reference time
  int n1=spike1.size();
  int n2=spike2.size();
  NumericVector recurback1(n1);
  NumericVector recurfor1(n1);
  //
  int i,j;
  //
  if (n1==0 || n2==0)
    stop("Length of at least one input vector is zero!");
  //
  int jref=0;
  for(i=0; i<n1 ; i++)
  {
    if (ISNAN(spike1[i]))
    {
      recurfor1[i]=R_NaN;
      recurback1[i]=R_NaN;
      continue;
    } //else
    for (j=jref; j<n2; j++)
    {
      if (ISNAN(spike2[j])) continue; // invalid event, ignore
      if (spike2[j]>spike1[i])
      {
        //if there is a previous spike2, there is a backward rec
        if (j>0)
          if(ISNAN(spike2[j-1]))
            recurback1[i]=R_NaN; //last event is nan: no recurt 
          else
            recurback1[i]=spike1[i]-spike2[j-1];
          else
            recurback1[i]=R_NaN;
          //
          if(ISNAN(spike2[j-1]))
            recurfor1[i]=R_NaN;  //last event is nan: no recurt
          else		
            recurfor1[i]=spike2[j]-spike1[i];
          //
          //restart there
          jref=j-1;
          if (jref<0) jref=0;
          
          //next spike1
          break; 
      }
      else if (spike2[j]==spike1[i])
      {
        recurfor1[i]=(double)0;
        recurback1[i]=(double)0;
        break;
      }
    }	    
    // treat the case where the loop on spike2
    // failed to find a forward recurrence time
    if (j==n2 && spike2[n2-1]<spike1[i])
    {
      jref=n2; //if spike1 is properly sorted, restart here!
      recurback1[i]=spike1[i]-spike2[j-1];
      recurfor1[i]=R_NaN;
    }
  }
  List lout = List::create(Named("tback") = recurback1, _["tforw"] = recurfor1);
  return lout;
}


// [[Rcpp::export]]
NumericVector ampvstimeCpp(NumericVector st, NumericVector sa, NumericVector tv)
{
  // st: vector of spike times
  // sa: vector of spike amplitudes
  // tv: time vector (breakpoints)
  int i;
  if (st.size()!=sa.size())
    stop("Spike time & amp vectors must have same size!");
  int j=0;
  NumericVector out(tv.size());
  for(i=0; i<tv.size(); i++) {
    if(st[j]<=tv[i]) {
      NumericVector a(0);
      while((st[j]<=tv[i]) & (j<st.size())) {
        a.push_back(sa[j]);
        j+=1;
      }
      out[i]=mean(a);
    } else {
      out[i]=R_NaN;
    }
  }
  return(out);
}


// [[Rcpp::export]]
List crosscorrCpp(NumericVector spike1,
                  NumericVector spike2, 
                  double window,
                  double binsize)
{
  int i,j,jref,bin,n,n1,n2,size,zbin;
  jref=0;
  n1=spike1.size();
  n2=spike2.size();
  size=2*ceil(window/binsize)+1;
  zbin=(size-1)/2;
  //
  IntegerVector bintable(size);
  //
  double delay,left,right,fullwindow;
  fullwindow=binsize*(round(window/binsize)+0.5);
  //
  short firstime;
  //
  for(i=0;i<n1;i++)
  {
    left=spike1[i]-fullwindow;
    right=spike1[i]+fullwindow;
    firstime=FALSE;
    for (j=jref;j<n2;j++)
    {
      if (spike2[j]<left)
        continue;
      else if (spike2[j]>=left)
      {
        if (!firstime)
        {
          jref=j; /*first good spike2*/
          firstime=TRUE;
        }
        if (spike2[j]>right)
          break;
        else
        {
          delay=spike2[j]-spike1[i];
          bin=zbin+round(delay/binsize);
        }
        bintable[bin]++;
        n++;
      }
    }
    Rcpp::checkUserInterrupt();
  }
  return List::create(
    _["bintable"] = bintable,
    _["size"] = size,
    _["zbin"] = zbin);
}

// [[Rcpp::export]]
List CtaCpp(IntegerVector t, NumericVector b, IntegerVector window,
         NumericVector m, NumericVector s2, NumericVector w)
{
  int i, j, nt, nb, nwindow;
  int indt;
  double cas,prevmean;
  //
  nt = t.size();
  nb = b.size();
  nwindow = window.size();
  //
  for (i = 0; i < nt; i++)
  {
    for (j=0; j < nwindow; j++)
    {
      indt = t[i] + window[j];
      if (indt < 0 || indt >= nb)
        continue;
      else
        cas=b[indt];
      w[j] += 1;
      prevmean = m[j];
      m[j] += (cas - prevmean) / w[j];
      s2[j] += (cas - prevmean)*(cas -  m[j]);
    }
    R_CheckUserInterrupt();
  }
  return List::create(
    _["mean"] = m,
    _["s2"] = s2,
    _["N"] = w);
}

// [[Rcpp::export]]
List mCtaCpp(IntegerVector t, IntegerVector level, NumericVector b,
            IntegerVector window,
            NumericVector m, NumericVector s2, NumericVector w)
{
  int i, j, k, nt, N, nwindow;
  int indt;
  double cas, prevmean;
  //
  nt = t.size();
  N = b.size();
  nwindow = window.size();
  //
  for (i = 0 ; i < nt ; i++)
  {
    for (j = 0; j < nwindow; j ++)
    {
      indt = t[i] + window[j];
      if (indt < 0 || indt >= N)
        continue;
      else
        cas=b[indt];
      k= j + nwindow * level[i];
      w[k] += 1;
      prevmean = m[k];
      m[k] += (cas - prevmean) / w[k];
      s2[k] += (cas - prevmean)*(cas -  m[k]);
    } 
    Rcpp::checkUserInterrupt();
  }
  return List::create(
    _["mean"] = m,
    _["s2"] = s2,
    _["N"] = w);
}

// [[Rcpp::export]]
NumericVector pitch_roll_Cpp(NumericVector G)
{
  NumericVector v(2);
  v(0) = -atan(G(0)/sqrt(pow(G(1),2)+pow(G(2),2)));
  v(1) = atan(G(1)/G(2));
  return(v);
}

// [[Rcpp::export]]
NumericMatrix tilt_angles_Cpp(NumericMatrix G, bool rad)
{
  double f;
  if(rad)
    f=1;
  else
    f=180/M_PI;
  NumericMatrix m(1,2);
  m(0,0) = -atan(G(0,0)/sqrt(pow(G(0,1),2)+pow(G(0,2),2))) * f;
  m(0,1) = atan(G(0,1)/G(0,2)) * f;
  return(m);
}

// [[Rcpp::export]]
NumericMatrix convolve_2d_tricks_Cpp(NumericMatrix sample, NumericMatrix kernel)
{
  int x_s = sample.nrow();
  int x_k = kernel.nrow();
  int y_s = sample.ncol();
  int y_k = kernel.ncol();
  //
  NumericMatrix output(x_s + x_k - 1, y_s + y_k - 1);
  double* output_row_col_j;
  double sample_row_col = 0.0;
  double* kernel_j;
  //
  //
  for (int row = 0; row < x_s; row++) {
    for (int col = 0; col < y_s; col++) {
      sample_row_col = sample(row,col);
      //
      //
      for (int j = 0; j < y_k; j++) {
        output_row_col_j = & output( row, col+j );
        kernel_j = &kernel(0,j);
        //
        for (int i = 0; i < x_k; i++) {
          output_row_col_j[i] += sample_row_col * kernel_j[i];
        }
      }
    }
  }
  return output;
}

// [[Rcpp::export]]
void comb_Cpp(int N, int K)
  // Combinations of K elements taken in N elements.
{
  std::string bitmask(K, 1); // K leading 1's
  bitmask.resize(N, 0); // N-K trailing 0's

  // print integers and permute bitmask
  do {
    for (int i = 0; i < N; ++i) // [0..N-1] integers
    {
      if (bitmask[i]) std::cout << " " << i;
    }
    std::cout << std::endl;
  } while (std::prev_permutation(bitmask.begin(), bitmask.end()));
}

// [[Rcpp::export]]
Rcpp::NumericMatrix matrix_subset_col_Cpp(Rcpp::NumericMatrix x, Rcpp::IntegerVector y) {
  // Extract subset of columns from matrix.
  // Determine the number of observations
  int n_cols_out = y.size();
  // Create an output matrix
  Rcpp::NumericMatrix out = Rcpp::no_init(x.nrow(), n_cols_out);
  // Loop through each column and copy the data.
  for(unsigned int z = 0; z < n_cols_out; ++z) {
    out(Rcpp::_, z) = x(Rcpp::_, y[z]);
  }
  return out;
}

// [[Rcpp::export]]
Rcpp::NumericMatrix matrix_subset_row_Cpp(Rcpp::NumericMatrix x, Rcpp::IntegerVector y) {
  // Extract subset of rows from matrix.
  // Determine the number of observations
  int n_rows_out = y.size();
  // Create an output matrix
  Rcpp::NumericMatrix out = Rcpp::no_init(n_rows_out,x.ncol());
  // Loop through each column and copy the data.
  for(unsigned int z = 0; z < n_rows_out; ++z) {
    out(z,Rcpp::_) = x(y[z],Rcpp::_);
  }
  return out;
}

// [[Rcpp::export]]
Rcpp::NumericVector leakCpp(Rcpp::NumericVector x, double rho) {
  // Leaky integration
  if (rho < 0 || rho > 1)
    stop("rho must be comprised between 0 and 1.");
  NumericVector out(x.size());
  out[0] = x[0];
  for(unsigned int i = 1; i < x.size(); ++i) {
    out[i] = x[i] + rho * out[i-1];
  }
  return(out);
}