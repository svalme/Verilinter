// Breadth test suite for INPUT_NET_PORT_WRITE
// Category: connectivity_and_hierarchy
//
// A write to an input port that is not known to be a variable: a net port. A continuous write to it is accepted
// and turns the port into an inout port. An input port declared as a variable rejects every write:
// NO_INPUT_PORT_WRITE.

// breadth: reports | A continuous assign to an input port declared as a wire is reported: the port becomes an inout port.
// pair: input-port-net-vs-variable
module top(input wire in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: clean | A continuous assign to an input port declared as a variable is not reported here: the language rejects it, and NO_INPUT_PORT_WRITE reports it.
// pair: input-port-net-vs-variable
module top(input logic in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: reports | A continuous assign to an input port that states no kind (a net by default) is reported.
// pair: input-port-default-kind
module top(input in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: clean | A continuous assign to an input port with an explicit data type (a variable) is not reported here.
// pair: input-port-default-kind
module top(input reg in, output wire out);
  assign in = 1'b0;
  assign out = 1'b1;
endmodule

// breadth: clean | An input net port that is only read is not reported.
module top(input wire in, output wire out);
  assign out = in;
endmodule

// breadth: reports | A continuous assign to one bit of an input vector declared as a wire is reported.
module top(input wire [3:0] in, output wire out);
  assign in[0] = 1'b0;
  assign out = in[1];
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
