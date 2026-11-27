// Breadth test suite for MULTIPLE_INSTANCE_NET_DRIVERS
// Category: connectivity_and_hierarchy
//
// Two or more instances bind output or inout ports to the same signal, and the signal is not known to be a variable.
// A net resolves its drivers, so the code is legal and the value depends on what each instance drives. A variable
// accepts one continuous driver: MULTIPLE_INSTANCE_DRIVER_CONFLICT.

// breadth: reports | Two distinct instances connecting output ports to the same wire are reported.
// pair: two-instances-net-vs-variable
module sub(output wire out);
endmodule
module top;
  wire x;
  sub u1(.out(x));
  sub u2(.out(x));
endmodule

// breadth: clean | Two distinct instances connecting output ports to the same variable are not reported here: the language rules the pair out, and MULTIPLE_INSTANCE_DRIVER_CONFLICT reports it.
// pair: two-instances-net-vs-variable
module sub(output wire out);
endmodule
module top;
  logic x;
  sub u1(.out(x));
  sub u2(.out(x));
endmodule

// breadth: clean | One instance driving a wire and a second instance receiving it on an input port are not reported.
module producer(output wire out);
endmodule
module consumer(input wire in);
endmodule
module top;
  wire x;
  producer u1(.out(x));
  consumer u2(.in(x));
endmodule

// breadth: reports | Two distinct instances connecting output ports to the same bit of a vector wire are reported.
// pair: two-instances-net-bits
module sub(output wire out);
endmodule
module top;
  wire [1:0] x;
  sub u1(.out(x[0]));
  sub u2(.out(x[0]));
endmodule

// breadth: clean | Two distinct instances connecting output ports to provably disjoint bits of a vector wire are not reported.
// pair: two-instances-net-bits
module sub(output wire out);
endmodule
module top;
  wire [1:0] x;
  sub u1(.out(x[0]));
  sub u2(.out(x[1]));
endmodule

// breadth: reports | Two distinct instances connecting inout ports to the same wire are reported.
module sub(inout wire io);
endmodule
module top;
  wire x;
  sub u1(.io(x));
  sub u2(.io(x));
endmodule

// breadth: reports | Two distinct instances connecting inout ports to the same tri-state bus are reported: the policy does not exempt the shared-bus idiom.
module tri_driver(inout wire bus);
endmodule
module top;
  wire bus;
  tri_driver u1(.bus(bus));
  tri_driver u2(.bus(bus));
endmodule
