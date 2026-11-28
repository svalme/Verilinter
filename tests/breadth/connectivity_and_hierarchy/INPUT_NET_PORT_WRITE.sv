// Breadth test suite for INPUT_NET_PORT_WRITE
// Category: connectivity_and_hierarchy
//
// A continuous write (a continuous assign, an instance output) to an input port that is a net. With the port kind
// omitted an input port is a net of the default net type, whatever its data type, so `input logic p` is a net. The
// language accepts the write and coerces the port to an inout port, with a warning. A write the language rejects (any
// write to an input declared with `var`, a procedural write to an input net) is NO_INPUT_PORT_WRITE.

// breadth: reports | A continuous assign to an input port declared as a wire is reported: the port becomes an inout port.
// pair: input-port-net-vs-var
module top(input wire in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: clean | A continuous assign to an input port declared with var is not reported here: the language rejects it, and NO_INPUT_PORT_WRITE reports it.
// pair: input-port-net-vs-var
module top(input var logic in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: reports | A continuous assign to an input port that states no kind (a net by default) is reported.
module top(input in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: reports | A continuous assign to an input port with an explicit data type and no var is reported: the port is a net.
// pair: input-port-data-type-continuous-vs-procedural
module top(input logic in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: clean | A procedural write to the same input port is not reported here: a net cannot be procedurally assigned, and NO_INPUT_PORT_WRITE reports it.
// pair: input-port-data-type-continuous-vs-procedural
module top(input logic in, output reg out);
  always @* begin
    in = 1'b0;
    out = in;
  end
endmodule

// breadth: reports | A continuous assign to an input port declared reg with no var is reported: the port is a net.
module top(input reg in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: reports | A continuous assign to an input port declared in the port list and then as a net below is reported.
module top(in, out);
  input in;
  output wire out;
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: reports | A continuous assign to one bit of an input vector declared as a wire is reported.
module top(input wire [3:0] in, output wire out);
  assign in[0] = 1'b0;
  assign out = in[1];
endmodule

// breadth: clean | An input net port that is only read is not reported.
module top(input wire in, output wire out);
  assign out = in;
endmodule

// breadth: clean | The declared default value of an input port is not a write.
module top(input logic in = 1'b0, output wire out);
  assign out = in;
endmodule

// breadth: clean | An inout net port driven by a continuous assign is not an input port write.
module top(inout wire io, input wire en, input wire d);
  assign io = en ? d : 1'bz;
endmodule

// breadth: clean | A task input argument shadowing an input net port name is not reported when assigned.
module top(input wire a, output wire out);
  task t(input logic a);
    a = 1'b1;
  endtask
  assign out = a;
endmodule
