// Breadth test suite for CIRCULAR_MODULE_INSTANTIATION
// Category: connectivity_and_hierarchy
//
// Tests detection of circular module instantiation topologies (cycles in the
// instantiation graph), covering direct self-instantiation, 2-module mutual cycles,
// and 3-module rings, contrasting with linear hierarchies, DAGs (diamonds), and leaf modules.

// breadth: reports | Direct self-instantiating module creating a 1-node cycle is reported.
// pair: p1
module self_instantiating_cycle;
  self_instantiating_cycle u_recurse ();
endmodule

// breadth: clean | Leaf module without child instantiations is not reported.
// pair: p1
module linear_leaf_module;
endmodule

// breadth: clean | Module instantiating a child module in a linear hierarchy without cycles is not reported.
module linear_top_module;
  linear_leaf_module u_leaf ();
endmodule

// breadth: reports | Mutual 2-module instantiation cycle between modules A and B is reported.
// pair: p2
module mutual_module_a;
  mutual_module_b u_b ();
endmodule

module mutual_module_b;
  mutual_module_a u_a ();
endmodule

// breadth: clean | One-way hierarchical parent-to-child instantiation without back-edges is not reported.
// pair: p2
module hierarchical_parent;
  hierarchical_child u_child ();
endmodule

module hierarchical_child;
endmodule

// breadth: reports | 3-module circular instantiation ring (node 1 -> node 2 -> node 3 -> node 1) is reported.
// pair: p3
module ring_node_1;
  ring_node_2 u_next ();
endmodule

module ring_node_2;
  ring_node_3 u_next ();
endmodule

module ring_node_3;
  ring_node_1 u_cycle ();
endmodule

// breadth: clean | 3-stage linear pipeline hierarchy without feedback edges is not reported.
// pair: p3
module pipeline_stage_1;
  pipeline_stage_2 u_next ();
endmodule

module pipeline_stage_2;
  pipeline_stage_3 u_next ();
endmodule

module pipeline_stage_3;
endmodule

// breadth: reports | 4-module instantiation ring creating a cycle is reported.
// pair: p4
module ring_four_1;
  ring_four_2 u_2 ();
endmodule

module ring_four_2;
  ring_four_3 u_3 ();
endmodule

module ring_four_3;
  ring_four_4 u_4 ();
endmodule

module ring_four_4;
  ring_four_1 u_back ();
endmodule

// breadth: clean | Diamond-shaped DAG hierarchy with multiple branches sharing a leaf module is not reported.
// pair: p4
module diamond_top;
  diamond_branch_a u_a ();
  diamond_branch_b u_b ();
endmodule

module diamond_branch_a;
  diamond_leaf u_leaf ();
endmodule

module diamond_branch_b;
  diamond_leaf u_leaf ();
endmodule

module diamond_leaf;
endmodule

// breadth: clean | Module instantiating multiple distinct instances of the same child module is not reported.
module multi_instance_same_child;
  diamond_leaf u_inst1 ();
  diamond_leaf u_inst2 ();
endmodule

// breadth: clean | Reduction tree that instantiates itself in the else branch of a guard that ends the recursion at one input is not reported.
// pair: p5
module reduce_tree_ends #(parameter int N = 4) (input logic [N-1:0] d, output logic y);
  if (N == 1) begin : g_leaf
    assign y = d[0];
  end else begin : g_split
    logic lo, hi;
    reduce_tree_ends #(N / 2) u_lo (.d(d[N/2-1:0]), .y(lo));
    reduce_tree_ends #(N - N / 2) u_hi (.d(d[N-1:N/2]), .y(hi));
    assign y = lo | hi;
  end
endmodule

// breadth: reports | Self-instantiation under a guard that never turns false (the parameter grows on every level) is reported.
// pair: p5
module recurse_guard_never_ends #(parameter int N = 1) ();
  if (N > 0) begin : g_next
    recurse_guard_never_ends #(N + 1) u_next ();
  end
endmodule

// breadth: clean | The same tree is not reported when its instance passes a value that reaches the end.
// pair: p6
module reduce_tree_four #(parameter int N = 4) ();
  if (N == 1) begin : g_leaf
  end else begin : g_split
    reduce_tree_four #(N / 2) u_half ();
  end
endmodule

module reduce_tree_four_wrapper;
  reduce_tree_four #(4) u_four ();
endmodule

// breadth: reports | A tree whose default parameters end the recursion is reported when an instance passes a value that never reaches the end.
// pair: p6
module reduce_tree_zero #(parameter int N = 4) ();
  if (N == 1) begin : g_leaf
  end else begin : g_split
    reduce_tree_zero #(N / 2) u_half ();
  end
endmodule

module reduce_tree_zero_wrapper;
  reduce_tree_zero #(0) u_zero ();
endmodule

// breadth: clean | Mutual recursion that a depth guard ends is not reported.
// pair: p7
module depth_a #(parameter int DEPTH = 2) ();
  if (DEPTH > 0) begin : g_down
    depth_b #(DEPTH - 1) u_b ();
  end
endmodule

module depth_b #(parameter int DEPTH = 2) ();
  depth_a #(DEPTH) u_a ();
endmodule

// breadth: reports | Mutual recursion whose depth guard grows on every level is reported.
// pair: p7
module depth_up_a #(parameter int DEPTH = 2) ();
  if (DEPTH > 0) begin : g_up
    depth_up_b #(DEPTH + 1) u_b ();
  end
endmodule

module depth_up_b #(parameter int DEPTH = 2) ();
  depth_up_a #(DEPTH) u_a ();
endmodule

// breadth: clean | A generate branch that holds a self-instantiation and is never taken is not reported.
module dead_branch_self #(parameter int ON = 0) ();
  if (ON != 0) begin : g_never
    dead_branch_self #(ON) u_self ();
  end
endmodule

// breadth: clean | A tree that instantiates itself twice per level is not reported when a depth parameter ends the recursion.
// pair: p8
module binary_tree_ends #(parameter int D = 3) ();
  if (D > 0) begin : g_kids
    binary_tree_ends #(D - 1) u_l ();
    binary_tree_ends #(D - 1) u_r ();
  end
endmodule

// breadth: reports | A tree that instantiates itself twice per level and never ends is reported, and the run ends under a real top.
// pair: p8
module binary_tree_never_ends ();
  binary_tree_never_ends u_l ();
  binary_tree_never_ends u_r ();
endmodule

module binary_tree_wrapper;
  binary_tree_never_ends u_root ();
endmodule
