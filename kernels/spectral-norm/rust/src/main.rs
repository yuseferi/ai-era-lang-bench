//! CLBG spectral-norm: naive single-threaded port, 1:1 with ../c/main.c and ../blood/main.blood.
use std::env;
use std::process;

#[inline]
fn eval_a(i: u64, j: u64) -> f64 {
    let s = i + j;
    let denom = ((s * (s + 1)) >> 1) + i + 1;
    1.0 / denom as f64
}

fn eval_a_times_u(n: usize, u: &[f64], au: &mut [f64]) {
    for i in 0..n {
        let mut sum = 0.0;
        for j in 0..n {
            sum += eval_a(i as u64, j as u64) * u[j];
        }
        au[i] = sum;
    }
}

fn eval_at_times_u(n: usize, u: &[f64], atu: &mut [f64]) {
    for i in 0..n {
        let mut sum = 0.0;
        for j in 0..n {
            sum += eval_a(j as u64, i as u64) * u[j];
        }
        atu[i] = sum;
    }
}

fn eval_ata_times_u(n: usize, u: &[f64], atau: &mut [f64], tmp: &mut [f64]) {
    eval_a_times_u(n, u, tmp);
    eval_at_times_u(n, tmp, atau);
}

fn main() {
    let n: usize = match env::args().nth(1) {
        Some(s) => s.parse().unwrap_or_else(|_| {
            eprintln!("error: invalid N: {s}");
            process::exit(2);
        }),
        None => 2500,
    };
    let mut u = vec![1.0f64; n];
    let mut v = vec![0.0f64; n];
    let mut tmp = vec![0.0f64; n];
    for _ in 0..10 {
        eval_ata_times_u(n, &u, &mut v, &mut tmp);
        eval_ata_times_u(n, &v, &mut u, &mut tmp);
    }
    let (mut vbv, mut vv) = (0.0f64, 0.0f64);
    for i in 0..n {
        let vi = v[i];
        vbv += u[i] * vi;
        vv += vi * vi;
    }
    println!("{:.9}", (vbv / vv).sqrt());
}
