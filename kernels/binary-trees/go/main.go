// CLBG binary-trees: naive single-threaded port, 1:1 with ../c/main.c and ../blood/main.blood.
// One heap node per tree vertex including leaves; Go's garbage collector reclaims trees.
package main

import (
	"bufio"
	"fmt"
	"os"
	"strconv"
)

type Node struct {
	left, right *Node
}

func bottomUpTree(depth uint64) *Node {
	if depth == 0 {
		return &Node{}
	}
	return &Node{left: bottomUpTree(depth - 1), right: bottomUpTree(depth - 1)}
}

func itemCheck(n *Node) uint64 {
	if n.left == nil {
		return 1
	}
	return 1 + itemCheck(n.left) + itemCheck(n.right)
}

func main() {
	n := uint64(16)
	if len(os.Args) > 1 {
		v, err := strconv.ParseUint(os.Args[1], 10, 64)
		if err != nil {
			fmt.Fprintf(os.Stderr, "error: invalid N: %s\n", os.Args[1])
			os.Exit(2)
		}
		n = v
	}
	out := bufio.NewWriter(os.Stdout)
	defer out.Flush()

	minDepth := uint64(4)
	maxDepth := n
	if minDepth+2 > n {
		maxDepth = minDepth + 2
	}
	stretchDepth := maxDepth + 1
	fmt.Fprintf(out, "stretch tree of depth %d\t check: %d\n", stretchDepth, itemCheck(bottomUpTree(stretchDepth)))

	longLived := bottomUpTree(maxDepth)
	for depth := minDepth; depth <= maxDepth; depth += 2 {
		iterations := uint64(1) << (maxDepth - depth + minDepth)
		check := uint64(0)
		for i := uint64(0); i < iterations; i++ {
			check += itemCheck(bottomUpTree(depth))
		}
		fmt.Fprintf(out, "%d\t trees of depth %d\t check: %d\n", iterations, depth, check)
	}
	fmt.Fprintf(out, "long lived tree of depth %d\t check: %d\n", maxDepth, itemCheck(longLived))
}
