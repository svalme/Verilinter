// Breadth test suite for INSTANCE_OUTPUT_NET_DRIVER_CONFLICT
// Category: connectivity_and_hierarchy
//
// An instance output or inout port drives a signal that is not known to be a variable, and a continuous assign or
// another instance port also drives it. A net resolves its continuous drivers, so the code is legal and the value
// depends on what each driver drives. A variable, or a procedural writer, is INSTANCE_OUTPUT_DRIVER_CONFLICT.

// breadth: reports | An instance output connecting to a wire that a continuous assign also drives is reported.
// pair: instance-output-net-vs-variable
module sub(output wire out);
endmodule
module top(input a);
  wire x;
  assign x = a;
  sub u_sub(.out(x));
endmodule

// breadth: clean | The same connection to a variable is not reported here: the language rules the pair out, and INSTANCE_OUTPUT_DRIVER_CONFLICT reports it.
// pair: instance-output-net-vs-variable
module sub(output wire out);
endmodule
module top(input a);
  logic x;
  assign x = a;
  sub u_sub(.out(x));
endmodule

// breadth: reports | An instance inout port connected to a wire driven by a continuous assign is reported.
module sub(inout wire io);
endmodule
module top;
  wire x;
  assign x = 1'b0;
  sub u_sub(.io(x));
endmodule

// breadth: clean | An instance output connecting to a wire that is not written elsewhere in the module is not reported.
module sub(output wire out);
endmodule
module top;
  wire x;
  sub u_sub(.out(x));
endmodule

// breadth: clean | An instance input connecting to a wire driven by a continuous assign is not reported.
module sub(input wire in);
endmodule
module top;
  wire x;
  assign x = 1'b1;
  sub u_sub(.in(x));
endmodule

// breadth: reports | An instance output and a continuous assign driving the same bit of a vector wire are reported.
// pair: instance-output-net-bits
module sub(output wire out);
endmodule
module top;
  wire [1:0] x;
  assign x[0] = 1'b0;
  sub u_sub(.out(x[0]));
endmodule

// breadth: clean | An instance output and a continuous assign driving provably disjoint bits of a vector wire are not reported.
// pair: instance-output-net-bits
module sub(output wire out);
endmodule
module top;
  wire [1:0] x;
  assign x[0] = 1'b0;
  sub u_sub(.out(x[1]));
endmodule

// breadth: clean | An instance output in a generate-if branch and a continuous assign in the mutually exclusive else branch are not reported.
module sub(output wire out);
endmodule
module top #(parameter EN = 1);
  wire x;
  if (EN) begin : g_inst
    sub u_sub(.out(x));
  end else begin : g_assign
    assign x = 1'b0;
  end
endmodule

// breadth: clean | An instance output connecting to a wire that a procedural block writes is not reported here: the write to a net from a procedural block is ruled out, and INSTANCE_OUTPUT_DRIVER_CONFLICT reports the pair.
module sub(output wire out);
endmodule
module top(input clk);
  wire x;
  always @(posedge clk) x = 1'b1;
  sub u_sub(.out(x));
endmodule
