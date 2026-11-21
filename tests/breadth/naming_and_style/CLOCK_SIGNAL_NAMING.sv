// Breadth tests for CLOCK_SIGNAL_NAMING
// Rule: Flags synchronous procedural blocks whose clock signal is not named 'clk' or suffixed with '_clk'.

// breadth: reports | Synchronous always block clocked by clock is reported because it is not named clk or suffixed with _clk.
// pair: bare_name
module sync_clock_bare_clock(input clock, output reg q);
  always @(posedge clock) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | Synchronous always block clocked by clk is not reported.
// pair: bare_name
module sync_clock_bare_clk(input clk, output reg q);
  always @(posedge clk) begin
    q <= 1'b0;
  end
endmodule

// breadth: reports | Clock signal clk_sys with clk prefix rather than _clk suffix is reported.
// pair: suffix_convention
module sync_clock_prefix_only(input clk_sys, output reg q);
  always @(posedge clk_sys) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | Clock signal sys_clk ending with _clk suffix is not reported.
// pair: suffix_convention
module sync_clock_suffixed_clk(input sys_clk, output reg q);
  always @(posedge sys_clk) begin
    q <= 1'b0;
  end
endmodule

// breadth: reports | Synchronous always_ff block clocked by single-letter signal c is reported.
// pair: always_ff_clock
module sync_always_ff_single_letter(input c, output logic q);
  always_ff @(posedge c) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | Synchronous always_ff block clocked by clk is not reported.
// pair: always_ff_clock
module sync_always_ff_clk(input clk, output logic q);
  always_ff @(posedge clk) begin
    q <= 1'b0;
  end
endmodule

// breadth: reports | Negedge synchronous clock ck without clk name or _clk suffix is reported.
// pair: negedge_clock
module sync_clock_negedge_ck(input ck, output reg q);
  always @(negedge ck) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | Negedge synchronous clock bus_clk with _clk suffix is not reported.
// pair: negedge_clock
module sync_clock_negedge_clk(input bus_clk, output reg q);
  always @(negedge bus_clk) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | Asynchronous block with two edge events is not reported because clock cannot be uniquely distinguished.
module async_reset_block_ignored(input clock, input rst_n, output reg q);
  always @(posedge clock or negedge rst_n) begin
    if (!rst_n) q <= 1'b0;
    else q <= 1'b1;
  end
endmodule

// breadth: clean | Combinational always_comb block without edge events is not reported.
module comb_always_ignored(input a, output reg y);
  always_comb begin
    y = a;
  end
endmodule

// breadth: reports | An internal signal named clk_i is not a port, so the port direction suffix is part of its name and it is reported.
// pair: port_direction_suffix
module internal_clock_with_suffix(input wire clk, output reg q);
  wire clk_i = clk;
  always @(posedge clk_i) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | An input port named clk_i carries the direction suffix of the port naming rule, so the clock name is clk and it is not reported.
// pair: port_direction_suffix
module input_clock_port_with_suffix(input wire clk_i, output reg q);
  always @(posedge clk_i) begin
    q <= 1'b0;
  end
endmodule

// breadth: clean | An input port named sys_clk_i is the clock sys_clk with the direction suffix and is not reported.
module input_clock_port_prefixed_with_suffix(input wire sys_clk_i, output reg q);
  always @(posedge sys_clk_i) begin
    q <= 1'b0;
  end
endmodule

// breadth: reports | An input port named ck_i has the stem ck after the direction suffix is taken off and is reported.
module input_clock_port_wrong_stem(input wire ck_i, output reg q);
  always @(posedge ck_i) begin
    q <= 1'b0;
  end
endmodule

// breadth: reports | Single-edge procedural block clocked by non-compliant clock signal name states its clock and is reported.
// pair: single_edge_vs_two_edges | stated/silent
module single_edge_vs_two_edges_reported (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always_ff @(posedge sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | Dual-edge procedural block with an asynchronous reset does not state which edge is the clock and is not reported.
// pair: single_edge_vs_two_edges | stated/silent
module single_edge_vs_two_edges_clean (
    input  logic sig_a,
    input  logic rst_n,
    input  logic d,
    output logic q
);
  always_ff @(posedge sig_a or negedge rst_n) begin
    if (!rst_n) q <= 1'b0;
    else        q <= d;
  end
endmodule

// breadth: reports | Edge-triggered procedural block clocked by non-compliant signal name states its clock and is reported.
// pair: single_edge_vs_zero_edges | stated/silent
module single_edge_vs_zero_edges_reported (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always @(posedge sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | Level-sensitive procedural block without edge events states no clock and is not reported.
// pair: single_edge_vs_zero_edges | stated/silent
module single_edge_vs_zero_edges_clean (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always @(sig_a) begin
    q = d;
  end
endmodule

// breadth: reports | Single-edge procedural block with non-compliant clock signal states its clock and is reported.
// pair: single_edge_vs_opposite_edges | stated/silent
module single_edge_vs_opposite_edges_reported (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always_ff @(posedge sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | Procedural block sensitive to both posedge and negedge of the same signal states no clock and is not reported.
// pair: single_edge_vs_opposite_edges | stated/silent
module single_edge_vs_opposite_edges_clean (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always_ff @(posedge sig_a or negedge sig_a) begin
    q <= d;
  end
endmodule

// breadth: reports | A clock qualified by a package scope is judged by its own name: sig_a is neither clk nor ends in _clk.
// pair: package_scoped_clock
package sig_pkg;
  logic sig_a;
endpackage

module package_scoped_clock_reported (
    input  logic d,
    output logic q
);
  always_ff @(posedge sig_pkg::sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | A clock qualified by a package scope is judged by its own name, so a package named anything may hold a clock named clk.
// pair: package_scoped_clock
package ck_pkg;
  logic clk;
endpackage

module package_scoped_clock_clean (
    input  logic d,
    output logic q
);
  always_ff @(posedge ck_pkg::clk) begin
    q <= d;
  end
endmodule

// breadth: reports | A clock that is a member of an interface port is judged by its own name: sig_a is neither clk nor ends in _clk.
// pair: interface_member_clock
interface sig_if;
  logic sig_a;
endinterface

module interface_member_clock_reported (
    sig_if bus,
    input  logic d,
    output logic q
);
  always_ff @(posedge bus.sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | A clock that is a member of an interface port is judged by its own name, so a port named anything may hold a clock named clk.
// pair: interface_member_clock
interface ck_if;
  logic clk;
endinterface

module interface_member_clock_clean (
    ck_if bus,
    input  logic d,
    output logic q
);
  always_ff @(posedge bus.clk) begin
    q <= d;
  end
endmodule

// breadth: reports | An edge event on a signal states that signal as the clock, as a rising or falling edge does, so a clock named sig_a is reported.
module edge_event_states_the_clock (
    input  logic sig_a,
    input  logic d,
    output logic q
);
  always @(edge sig_a) begin
    q <= d;
  end
endmodule

// breadth: clean | An edge event on a signal named clk states a clock that follows the convention and is not reported.
module edge_event_clock_named_clk (
    input  logic clk,
    input  logic d,
    output logic q
);
  always @(edge clk) begin
    q <= d;
  end
endmodule
