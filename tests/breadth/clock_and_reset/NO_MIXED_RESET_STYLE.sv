// Breadth test suite for NO_MIXED_RESET_STYLE
// Category: clock_and_reset
//
// Tests detection of mixed synchronous- and asynchronous-reset styles across
// sequential procedural blocks within the same module, contrasting with
// homogeneous reset styles, multi-module separation, and combinational blocks.

// breadth: reports | Synchronous and asynchronous reset blocks combined in the same module are reported.
// pair: p1
module mixed_sync_and_async_in_module (
    input  wire clk,
    input  wire rst_n,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  // Block 1: synchronous reset style (1 edge event)
  always_ff @(posedge clk) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  // Block 2: asynchronous reset style (2 edge events)
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: clean | Module containing only a synchronous reset block is not reported.
// pair: p1
module separate_module_sync_only (
    input  wire clk,
    input  wire rst_n,
    input  wire d,
    output reg  q
);
  always_ff @(posedge clk) begin
    if (!rst_n) q <= 1'b0;
    else        q <= d;
  end
endmodule

// breadth: clean | Module containing only an asynchronous reset block is not reported.
module separate_module_async_only (
    input  wire clk,
    input  wire rst_n,
    input  wire d,
    output reg  q
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q <= 1'b0;
    else        q <= d;
  end
endmodule

// breadth: reports | Synchronous block followed by asynchronous block is reported.
// pair: p2
module sync_first_then_async (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always @(posedge clk) begin
    if (rst) q1 <= 1'b0;
    else     q1 <= d1;
  end

  always @(posedge clk or posedge rst) begin
    if (rst) q2 <= 1'b0;
    else     q2 <= d2;
  end
endmodule

// breadth: clean | Multiple homogeneous synchronous reset blocks are not reported.
// pair: p2
module homogeneous_sync_blocks (
    input  wire clk,
    input  wire rst,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always @(posedge clk) begin
    if (rst) q1 <= 1'b0;
    else     q1 <= d1;
  end

  always @(posedge clk) begin
    if (rst) q2 <= 1'b0;
    else     q2 <= d2;
  end
endmodule

// breadth: reports | Asynchronous block followed by synchronous block is reported.
// pair: p3
module async_first_then_sync (
    input  wire clk,
    input  wire rst_n,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  always_ff @(posedge clk) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: clean | Multiple homogeneous asynchronous reset blocks are not reported.
// pair: p3
module homogeneous_async_blocks (
    input  wire clk,
    input  wire rst_n,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: reports | Two synchronous blocks that apply the module's asynchronous reset, beside an asynchronous block, are reported.
// pair: p4 | stated/silent
module sync_blocks_use_the_async_reset (
    input  wire clk,
    input  wire rst_n,
    input  wire d1,
    input  wire d2,
    input  wire d3,
    output reg  q1,
    output reg  q2,
    output reg  q3
);
  always_ff @(posedge clk) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  always_ff @(posedge clk) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q3 <= 1'b0;
    else        q3 <= d3;
  end
endmodule

// breadth: clean | Clocked blocks with no reset state no reset style, so they do not mix with an asynchronous reset block.
// pair: p4 | stated/silent
module blocks_without_reset_beside_async (
    input  wire clk,
    input  wire rst_n,
    input  wire d1,
    input  wire d2,
    input  wire d3,
    output reg  q1,
    output reg  q2,
    output reg  q3
);
  always_ff @(posedge clk) begin
    q1 <= d1;
  end

  always_ff @(posedge clk) begin
    q2 <= d2;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q3 <= 1'b0;
    else        q3 <= d3;
  end
endmodule

// breadth: clean | A clocked block whose top-level condition is an enable, not a reset, states no reset style.
module enable_is_not_a_reset (
    input  wire clk,
    input  wire rst_n,
    input  wire en,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always_ff @(posedge clk) begin
    if (en) q1 <= d1;
  end

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: gap | A synchronous reset on one signal beside an asynchronous reset on another signal is a mix that is not detected, because a synchronous reset is recognized only when it tests a signal the module also uses asynchronously.
module sync_and_async_on_different_signals (
    input  wire clk,
    input  wire srst,
    input  wire arst_n,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  always_ff @(posedge clk) begin
    if (srst) q1 <= 1'b0;
    else      q1 <= d1;
  end

  always_ff @(posedge clk or negedge arst_n) begin
    if (!arst_n) q2 <= 1'b0;
    else         q2 <= d2;
  end
endmodule

// breadth: clean | Different active polarities in asynchronous blocks share the 2-edge style and are not reported.
module mixed_active_levels_both_async (
    input  wire clk,
    input  wire rst_high,
    input  wire rst_low_n,
    input  wire d1,
    input  wire d2,
    output reg  q1,
    output reg  q2
);
  // Both blocks have 2 edge events (async style), even with different polarities
  always_ff @(posedge clk or posedge rst_high) begin
    if (rst_high) q1 <= 1'b0;
    else          q1 <= d1;
  end

  always_ff @(posedge clk or negedge rst_low_n) begin
    if (!rst_low_n) q2 <= 1'b0;
    else            q2 <= d2;
  end
endmodule

// breadth: clean | Synchronous sequential block mixed with combinational block is not reported.
module sync_with_combinational_block (
    input  wire clk,
    input  wire d,
    output reg  q,
    output reg  comb_out
);
  always_ff @(posedge clk) begin
    q <= d;
  end

  always_comb begin
    comb_out = ~d;
  end
endmodule

// breadth: clean | Single sequential block with reset is not reported.
module single_reset_used_one_style (
    input  wire clk,
    input  wire rst,
    input  wire d,
    output reg  q
);
  always_ff @(posedge clk) begin
    if (rst) q <= 1'b0;
    else     q <= d;
  end
endmodule

// breadth: reports | An asynchronous-reset block and a synchronous-reset block in two independent generate branches can be built together and are reported.
// pair: generate_branches_built_together
module independent_generate_branches #(
    parameter bit ASYNC_ON = 1'b1,
    parameter bit SYNC_ON = 1'b1
) (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  if (ASYNC_ON) begin : g_async
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) q1 <= 1'b0;
      else        q1 <= d1;
    end
  end
  if (SYNC_ON) begin : g_sync
    always_ff @(posedge clk) begin
      if (!rst_n) q2 <= 1'b0;
      else        q2 <= d2;
    end
  end
endmodule

// breadth: clean | An asynchronous-reset block and a synchronous-reset block in the two branches of one generate if are never built together and are not reported.
// pair: generate_branches_built_together
module exclusive_generate_branches #(
    parameter bit USE_ASYNC = 1'b1
) (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  if (USE_ASYNC) begin : g_async
    always_ff @(posedge clk or negedge rst_n) begin
      if (!rst_n) q1 <= 1'b0;
      else        q1 <= d1;
    end
  end else begin : g_sync
    always_ff @(posedge clk) begin
      if (!rst_n) q2 <= 1'b0;
      else        q2 <= d2;
    end
  end
endmodule

// breadth: reports | A reset that is a member of an interface port, tested in a synchronous block beside an asynchronous block on the same member, is reported.
// pair: interface_member_reset | stated/silent
interface rst_if;
  logic clk;
  logic rst_n;
endinterface

module interface_member_reset_reported (
    rst_if bus,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge bus.clk or negedge bus.rst_n) begin
    if (!bus.rst_n) q1 <= 1'b0;
    else            q1 <= d1;
  end

  always_ff @(posedge bus.clk) begin
    if (!bus.rst_n) q2 <= 1'b0;
    else            q2 <= d2;
  end
endmodule

// breadth: clean | A synchronous block that does not test the interface member the asynchronous block uses as its reset states no reset and is not reported.
// pair: interface_member_reset | stated/silent
interface rst_if_silent;
  logic clk;
  logic rst_n;
endinterface

module interface_member_reset_clean (
    rst_if_silent bus,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge bus.clk or negedge bus.rst_n) begin
    if (!bus.rst_n) q1 <= 1'b0;
    else            q1 <= d1;
  end

  always_ff @(posedge bus.clk) begin
    q2 <= d2;
  end
endmodule

// breadth: gap | A block whose top-level statement is a case on the reset signal is not recognized as stating a reset, so its mix with a synchronous-reset block is missed.
module case_on_the_reset_signal (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    case (rst_n)
      1'b0:    q1 <= 1'b0;
      default: q1 <= d1;
    endcase
  end

  always_ff @(posedge clk) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: reports | An asynchronous block whose only statement assigns through a conditional expression on the reset signal states that reset, so its mix with a synchronous-reset block is reported.
// pair: ternary_on_the_reset_signal | stated/silent
module ternary_on_the_reset_signal (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    q1 <= !rst_n ? 1'b0 : d1;
  end

  always_ff @(posedge clk) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule

// breadth: reports | A synchronous block whose only statement assigns through a conditional expression on a signal the module uses as an asynchronous reset states a synchronous reset, so the mix is reported.
module ternary_sync_reset_beside_async_if (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  always_ff @(posedge clk) begin
    q2 <= rst_n ? d2 : 1'b0;
  end
endmodule

// breadth: clean | A conditional expression on an enable that the module does not use as an asynchronous reset states no reset, so the block is not counted.
// pair: ternary_on_the_reset_signal | stated/silent
module ternary_on_an_enable (
    input  logic clk,
    input  logic rst_n,
    input  logic en,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q1 <= 1'b0;
    else        q1 <= d1;
  end

  always_ff @(posedge clk) begin
    q2 <= en ? d2 : q2;
  end
endmodule

// breadth: clean | A conditional expression inside a larger right-hand side is not the block's reset condition, so the block is not counted.
module ternary_inside_a_larger_expression (
    input  logic       clk,
    input  logic       rst_n,
    input  logic [1:0] d1,
    input  logic [1:0] d2,
    output logic [1:0] q1,
    output logic [1:0] q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) q1 <= 2'b00;
    else        q1 <= d1;
  end

  always_ff @(posedge clk) begin
    q2 <= d2 + (rst_n ? 2'd1 : 2'd0);
  end
endmodule

// breadth: gap | A reset test that follows another statement in the block is not recognized as stating a reset, so its mix with a synchronous-reset block is missed.
module reset_test_after_another_statement (
    input  logic clk,
    input  logic rst_n,
    input  logic d1,
    input  logic d2,
    output logic q1,
    output logic q2
);
  always_ff @(posedge clk or negedge rst_n) begin
    q1 <= d1;
    if (!rst_n) q1 <= 1'b0;
  end

  always_ff @(posedge clk) begin
    if (!rst_n) q2 <= 1'b0;
    else        q2 <= d2;
  end
endmodule
