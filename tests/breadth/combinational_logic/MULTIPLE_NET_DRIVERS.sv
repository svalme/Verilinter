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

// breadth: reports | A generate loop that runs past the expansion limit and drives one bit per iteration is read from its header, and an assign to a bit inside that range is reported.
// pair: loop-past-limit-one-bit-per-iteration
module top(input a, output wire [299:0] y);
  for (genvar i = 0; i < 300; i++) begin : g
    assign y[i] = a;
  end
  assign y[299] = a;
endmodule

// breadth: clean | A generate loop that runs past the expansion limit and drives one bit per iteration does not conflict with an assign to a bit outside the range it covers.
// pair: loop-past-limit-one-bit-per-iteration
module top(input a, output wire [399:0] y);
  for (genvar i = 0; i < 300; i++) begin : g
    assign y[i] = a;
  end
  assign y[399] = a;
endmodule

// breadth: reports | A loop past the expansion limit that drives a 4-bit slice per iteration, counting down, is read from its header, and an assign to a bit in the last slice is reported.
// pair: loop-past-limit-slice-per-iteration
module top(input a, output wire [1199:0] y);
  for (genvar i = 299; i >= 0; i--) begin : g
    assign y[4*i +: 4] = {4{a}};
  end
  assign y[1199] = a;
endmodule

// breadth: clean | A loop past the expansion limit that drives a 4-bit slice per iteration does not conflict with an assign to a bit past the last slice.
// pair: loop-past-limit-slice-per-iteration
module top(input a, output wire [1399:0] y);
  for (genvar i = 299; i >= 0; i--) begin : g
    assign y[4*i +: 4] = {4{a}};
  end
  assign y[1399] = a;
endmodule

// breadth: gap | A loop past the expansion limit that drives every third bit leaves gaps that one interval cannot describe, so an assign to a bit it does drive is not compared.
module top(input a, output wire [899:0] y);
  for (genvar i = 0; i < 300; i++) begin : g
    assign y[3*i] = a;
  end
  assign y[3] = a;
endmodule

// breadth: clean | A loop past the expansion limit that drives every third bit does not conflict with an assign to a bit between the bits it drives.
module top(input a, output wire [899:0] y);
  for (genvar i = 0; i < 300; i++) begin : g
    assign y[3*i] = a;
  end
  assign y[4] = a;
endmodule
