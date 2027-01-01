//! CLBG binary-trees: naive single-threaded port, 1:1 with ../c/main.c and ../blood/main.blood.
//! One `Box` allocation per tree vertex including leaves; trees are freed on drop.
use std::env;
use std::io::{self, BufWriter, Write};
use std::process;

struct Node {
    children: Option<(Box<Node>, Box<Node>)>,
}

fn bottom_up_tree(depth: u64) -> Box<Node> {
    if depth == 0 {
        Box::new(Node { children: None })
    } else {
        Box::new(Node {
            children: Some((bottom_up_tree(depth - 1), bottom_up_tree(depth - 1))),
        })
    }
}

fn item_check(node: &Node) -> u64 {
    match &node.children {
        None => 1,
        Some((l, r)) => 1 + item_check(l) + item_check(r),
    }
}

fn main() -> io::Result<()> {
    let n: u64 = match env::args().nth(1) {
        Some(s) => s.parse().unwrap_or_else(|_| {
            eprintln!("error: invalid N: {s}");
            process::exit(2);
        }),
        None => 16,
    };
    let mut out = BufWriter::new(io::stdout().lock());
    let min_depth = 4u64;
    let max_depth = if min_depth + 2 > n { min_depth + 2 } else { n };
    let stretch_depth = max_depth + 1;
    writeln!(out, "stretch tree of depth {stretch_depth}\t check: {}", item_check(&bottom_up_tree(stretch_depth)))?;

    let long_lived = bottom_up_tree(max_depth);
    let mut depth = min_depth;
    while depth <= max_depth {
        let iterations = 1u64 << (max_depth - depth + min_depth);
        let mut check = 0u64;
        for _ in 0..iterations {
            check += item_check(&bottom_up_tree(depth));
        }
        writeln!(out, "{iterations}\t trees of depth {depth}\t check: {check}")?;
        depth += 2;
    }
    writeln!(out, "long lived tree of depth {max_depth}\t check: {}", item_check(&long_lived))?;
    Ok(())
}
