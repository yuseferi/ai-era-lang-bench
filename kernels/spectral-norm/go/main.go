// CLBG spectral-norm: naive single-threaded port, 1:1 with ../c/main.c and ../blood/main.blood.
package main

import (
	"fmt"
	"math"
	"os"
	"strconv"
)

func evalA(i, j uint64) float64 {
	s := i + j
	denom := ((s * (s + 1)) >> 1) + i + 1
	return 1.0 / float64(denom)
}

func evalATimesU(n uint64, u, au []float64) {
	for i := uint64(0); i < n; i++ {
		sum := 0.0
		for j := uint64(0); j < n; j++ {
			sum += evalA(i, j) * u[j]
		}
		au[i] = sum
	}
}

func evalAtTimesU(n uint64, u, atu []float64) {
	for i := uint64(0); i < n; i++ {
		sum := 0.0
		for j := uint64(0); j < n; j++ {
			sum += evalA(j, i) * u[j]
		}
		atu[i] = sum
	}
}

func evalAtATimesU(n uint64, u, atau, tmp []float64) {
	evalATimesU(n, u, tmp)
	evalAtTimesU(n, tmp, atau)
}

func main() {
	n := uint64(2500)
	if len(os.Args) > 1 {
		v, err := strconv.ParseUint(os.Args[1], 10, 64)
		if err != nil {
			fmt.Fprintf(os.Stderr, "error: invalid N: %s\n", os.Args[1])
			os.Exit(2)
		}
		n = v
	}
	u := make([]float64, n)
	v := make([]float64, n)
	tmp := make([]float64, n)
	for i := range u {
		u[i] = 1.0
	}
	for iter := 0; iter < 10; iter++ {
		evalAtATimesU(n, u, v, tmp)
		evalAtATimesU(n, v, u, tmp)
	}
	var vbv, vv float64
	for i := uint64(0); i < n; i++ {
		vi := v[i]
		vbv += u[i] * vi
		vv += vi * vi
	}
	fmt.Printf("%.9f\n", math.Sqrt(vbv/vv))
}
