// Breadth test suite for MULTIPLE_NET_DRIVERS
// Category: combinational_logic
//
// A signal with more than one continuous driver that is not known to be a variable. A net resolves its drivers, so
// the code is legal and the value depends on what each driver drives. A variable accepts one continuous driver:
// that pair is NO_MULTIPLE_DRIVERS.

// breadth: reports | Two continuous assigns to a wire are reported: the language resolves the drivers, and a second assign added by mistake looks the same.
// pair: two-continuous-assigns-net-vs-variable
module top(input a, input b, output wire y);
  assign y = a;
  assign y = b;
endmodule

// breadth: clean | Two continuous assigns to a variable are not reported here: the language rules the pair out, and NO_MULTIPLE_DRIVERS reports it.
// pair: two-continuous-assigns-net-vs-variable
module top(input a, input b, output logic y);
  assign y = a;
  assign y = b;
endmodule

// breadth: reports | Two tri-state continuous assigns to a bus are reported: the policy does not exempt the shared-bus idiom.
module top(input a, input b, input en_a, input en_b, output wire y);
  assign y = en_a ? a : 1'bz;
  assign y = en_b ? b : 1'bz;
endmodule

// breadth: reports | Two continuous assigns to a net declared in the module body are reported.
module top(input a, input b, output y);
  wire w;
  assign w = a;
  assign w = b;
  assign y = w;
endmodule

// breadth: clean | A wire with one continuous assign is not reported.
module top(input a, output wire y);
  assign y = a;
endmodule

// breadth: reports | Two continuous assigns to the same bit of a vector net are reported.
// pair: net-bits
module top(input a, input b, output wire [1:0] y);
  assign y[0] = a;
  assign y[0] = b;
  assign y[1] = a;
endmodule

// breadth: clean | Two continuous assigns to different bits of a vector net are not reported.
// pair: net-bits
module top(input a, input b, output wire [1:0] y);
  assign y[0] = a;
  assign y[1] = b;
endmodule

// breadth: clean | Two continuous assigns in mutually exclusive generate branches are not reported.
module top #(parameter EN = 1)(input a, input b, output wire y);
  if (EN) begin : g_a
    assign y = a;
  end else begin : g_b
    assign y = b;
  end
endmodule

// breadth: clean | A wire driven by a continuous assign and read elsewhere is not reported.
module top(input a, output wire y, output wire z);
  wire w;
  assign w = a;
  assign y = w;
  assign z = w;
endmodule
