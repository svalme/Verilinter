// Breadth test suite for NO_NON_ANSI_INOUT_PORT
// Category: connectivity_and_hierarchy
//
// An inout port declared in the module body for a name that is in the non-ANSI port list. The language allows this
// older style, so the finding is a project convention. A body declaration of a name that is not a port is
// NO_INOUT_INTERNAL.

// breadth: reports | A scalar inout declared in the module body for a name in the port list is reported.
// pair: inout-port-in-list-vs-not
module body_inout_scalar (bus);
  inout bus;
  wire bus;
endmodule

// breadth: clean | An inout declared in the module body for a name that is not in the port list is not reported here: the language rejects it, and NO_INOUT_INTERNAL reports it.
// pair: inout-port-in-list-vs-not
module body_inout_not_a_port (a);
  input a;
  inout bus;
endmodule

// breadth: reports | A packed vector inout declared in the module body for a name in the port list is reported.
module body_inout_vector (bus);
  inout [7:0] bus;
  wire [7:0] bus;
endmodule

// breadth: reports | An inout wire declared in the module body with its type is reported.
module body_inout_wire (bus);
  inout wire [15:0] bus;
endmodule

// breadth: reports | Each inout declaration in the module body for a name in the port list is reported.
// expect: 2
module body_inouts (bus_a, bus_b);
  inout wire [3:0] bus_a;
  inout wire [3:0] bus_b;
endmodule

// breadth: clean | An inout declared in the ANSI port list is not reported.
module ansi_header_inout (
    inout wire bus
);
endmodule

// breadth: clean | An input declared in the module body for a name in the port list is not reported.
module body_input (data_in);
  input [7:0] data_in;
  wire [7:0] data_in;
endmodule

// breadth: clean | A module without any inout is not reported.
module no_inout;
  wire [3:0] local_wire;
endmodule
