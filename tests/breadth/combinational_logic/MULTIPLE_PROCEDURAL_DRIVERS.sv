// Breadth test suite for MULTIPLE_PROCEDURAL_DRIVERS
// Category: combinational_logic
//
// A variable written by more than one plain procedural block (two always blocks, an initial block beside an
// always block, two initial blocks). The language allows it and gives the writes no order.

// breadth: reports | A variable written by two plain always blocks with different sensitivity lists is reported: the lists do not make the writes exclusive.
// pair: plain-always-whole-variable-vs-disjoint-bits
module top(input a, input b, output logic y);
  always @(a) y = 1'b1;
  always @(b) y = 1'b0;
endmodule

// breadth: clean | The same two plain always blocks writing different bits of one vector are not reported.
// pair: plain-always-whole-variable-vs-disjoint-bits
module top(input a, input b, output logic [1:0] y);
  always @(a) y[0] = 1'b1;
  always @(b) y[1] = 1'b0;
endmodule

// breadth: reports | An initial block beside a plain clocked always block writing one variable is reported: the language gives no order between an initial block and an always block.
// pair: initial-versus-always-bits
module top(input clk, input d, output logic y);
  initial y = 1'b0;
  always @(posedge clk) y <= d;
endmodule

// breadth: clean | An initial block and a plain always block writing different bits of one vector are not reported.
// pair: initial-versus-always-bits
module top(input clk, input d, output logic [1:0] y);
  initial y[0] = 1'b0;
  always @(posedge clk) y[1] <= d;
endmodule

// breadth: reports | Two initial blocks writing one variable are reported: the language gives no order between them.
// pair: two-initial-blocks
module top(output logic y);
  initial y = 1'b0;
  initial y = 1'b1;
endmodule

// breadth: clean | Two initial blocks writing different variables are not reported.
// pair: two-initial-blocks
module top(output logic y, output logic z);
  initial y = 1'b0;
  initial z = 1'b1;
endmodule

// breadth: clean | An initial block beside an always_ff block is not reported here: the language rules the pair out, and NO_MULTIPLE_DRIVERS reports it.
// pair: checked-always-is-the-other-rule
module top(input clk, input d, output logic y);
  initial y = 1'b0;
  always_ff @(posedge clk) y <= d;
endmodule

// breadth: reports | Two plain always blocks writing one variable are reported here, the pair for the always_ff case.
// pair: checked-always-is-the-other-rule
module top(input clk, input d, output logic y);
  always @(posedge clk) y <= d;
  always @(negedge clk) y <= ~d;
endmodule

// breadth: clean | A continuous assign beside a plain always block is not reported here: the language rules the pair out, and NO_MULTIPLE_DRIVERS reports it.
// pair: continuous-assign-is-the-other-rule
module top(input clk, input d, output logic y);
  assign y = d;
  always @(posedge clk) y <= d;
endmodule

// breadth: reports | Two initial blocks and no continuous assign: the pair for the continuous-assign case is reported here.
// pair: continuous-assign-is-the-other-rule
module top(output logic y);
  initial y = 1'b0;
  initial y = 1'b1;
endmodule
