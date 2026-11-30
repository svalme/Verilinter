// Breadth test suite for NO_IMPLICIT_NET
// Category: declarations_and_types
//
// An undeclared name that the language turns into an implicit net under `default_nettype wire`: the left side of a
// continuous assignment, a port connection of a module instance, or a terminal of a gate. A name used anywhere else
// is an undeclared name and the language rejects it: UNDECLARED_VARIABLE.

// breadth: reports | An undeclared name on the left side of a continuous assign becomes an implicit net.
// pair: undeclared-left-versus-right
module top(input logic a);
  assign missing_net = a;
endmodule

// breadth: clean | An undeclared name as an operand on the right side is not reported here: the language rejects it, and UNDECLARED_VARIABLE reports it.
// pair: undeclared-left-versus-right
module top(input logic a, output logic o);
  assign o = missing_net & a;
endmodule

// breadth: reports | An undeclared name in a named port connection becomes an implicit net.
// pair: undeclared-port-connection-versus-select
module child(input a, output b);
endmodule
module top(input logic a);
  child u_child(.a(a), .b(missing_net));
endmodule

// breadth: clean | An undeclared name with a select in a port connection is not reported here: the language rejects it.
// pair: undeclared-port-connection-versus-select
module child(input a, output b);
endmodule
module top(input logic a);
  child u_child(.a(a), .b(missing_net[0]));
endmodule

// breadth: reports | An undeclared name in an ordered port connection becomes an implicit net.
module child(input a, output b);
endmodule
module top(input logic a);
  child u_child(a, missing_net);
endmodule

// breadth: reports | An undeclared name as a gate terminal becomes an implicit net.
module top(input logic a);
  not g_inv(missing_net, a);
endmodule

// breadth: reports | An undeclared name inside a concatenation on the left side of a continuous assign becomes an implicit net.
module top(input logic [1:0] a);
  wire known;
  assign {missing_net, known} = a;
endmodule

// breadth: reports | An undeclared name whose first use is on the left side is an implicit net even when it is read later.
// pair: undeclared-first-use
module top(input logic a, output logic o);
  assign missing_net = a;
  assign o = missing_net;
endmodule

// breadth: clean | An undeclared name whose first use is on the right side is not reported here, even when it is driven later: the language rejects it.
// pair: undeclared-first-use
module top(input logic a, output logic o);
  assign o = missing_net;
  assign missing_net = a;
endmodule

// breadth: clean | The first segment of a hierarchical path to a generate block is a scope, not a net.
module top(input logic a, output logic z);
  if (1) begin : g_blk
    logic t;
    assign t = a;
  end
  assign z = g_blk.t;
endmodule

// breadth: clean | A task called with no arguments is a call, not a net.
module top;
  reg clk;
  task spi_action;
    clk = 1;
  endtask
  initial begin
    spi_action;
  end
endmodule

// breadth: clean | A name an import could supply from a package no analysed file declares.
module top import other_pkg::*; (output logic o);
  assign o = FROM_OTHER;
endmodule

// breadth: reports | An undeclared name on the left side when every imported package is known.
package p_pkg;
  localparam int Known = 1;
endpackage
module top import p_pkg::*; (output logic o);
  assign o = Known;
  assign missing_net = 1'b0;
endmodule

// breadth: reports | Two sibling generate blocks that use the same undeclared name on the left each make an implicit net, so both are reported.
// expect: 2
module top(input wire a);
  if (1) begin : g1
    assign made_in_block = a;
  end
  if (1) begin : g2
    assign made_in_block = a;
  end
endmodule
